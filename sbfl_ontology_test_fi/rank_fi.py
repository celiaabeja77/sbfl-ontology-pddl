# 【這支程式在做什麼】考試：每一案做 SBFL → LOCM 建草稿 → 各版本的檢查 → 排名。不讀正確答案。
# 方法全部照搬（methods.py，已確認和之前的排名一模一樣），規則一條都不改。
# 全部排完後存指紋 frozen.json，對答案時會檢查排名沒被改過。
import csv
import hashlib
import traceback

import fi_paths as P
import methods as M
import ontology_build    # 原本的程式：LOCM 建草稿（不看錯誤 Domain 的前提和效果）
from pddl_io import read_domain_full, read_domain_signature, read_plan, read_problem
from rank_domains import sbfl   # 換 domain 測試用的 SBFL 算法（照搬）
from tools_json import read_json, write_json


def do_case(d, case):
    out = P.OUT / d / case
    out.mkdir(parents=True, exist_ok=True)
    tr = P.DATA / d / "traces"
    path = P.DATA / d / "cases" / case / "domain.pddl"
    plans = {t: read_plan(tr / "by_domain" / case / f"{t}.plan") for t in P.TRACE_IDS}
    problems = {t: read_problem(tr / "inputs/problems/all" / f"{case}__{t}.pddl") for t in P.TRACE_IDS}
    # ── SBFL ──
    rows, passed = sbfl(case, path, [(plans[t], problems[t]) for t in P.TRACE_IDS])
    if passed != [True, True, False, False]:
        raise RuntimeError(f"重播結果和題目說的不同：{passed}")
    with open(out / "ranking_blind.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    # ── LOCM 建草稿 ──
    ontology_build.DATA, ontology_build.TR = P.DATA / d / "cases", tr
    write_json(out / "ontology_base.json", ontology_build.build_case_full(case)["onto"])
    draft = read_json(out / "ontology_base.json")
    # ── 檢查 ──
    preds, params = read_domain_signature(path)
    _, dom = read_domain_full(path)
    pos, neg = M.load_rows(P.OUT / d, case, dom)
    flags, base, fixed = M.check(pos, draft, dom, plans, problems, preds, params)
    write_json(out / "flags.json", [{"assertion_id": r["assertion_id"], "literal": r["literal"],
                                     "rules": flags[r["assertion_id"]], "改過的動到固定的事": r["assertion_id"] in fixed}
                                    for r in pos if r["assertion_id"] in flags])
    write_json(out / "info.json", {"否定前提行數": len(neg), "候選行數": len(pos) + len(neg),
                                   "有名字的類別": len(M.locm_rules.learn(draft)[1]),
                                   "全部類別": len({s["sort"] for s in draft["states"]})})
    # ── 排名 ──
    frozen = {}
    for m in M.LABEL:
        result, score = M.ranking(m, pos, neg, flags, base, fixed)
        f = out / f"ranking_{m}.csv"
        with open(f, "w", encoding="utf-8", newline="") as h:
            w = csv.writer(h)
            w.writerow(["assertion_id", "action", "literal", "ochiai", "位置錯誤", "其他可疑", "規則1～5分數",
                        "best_rank", "worst_rank", "expected_rank"])
            for r, b, wr in result:
                k = r["assertion_id"]
                w.writerow([k, r["action"], r["literal"], r["ochiai"], *score[k], b, wr, (b + wr) / 2])
        frozen[f"{d}/{case}/{f.name}"] = hashlib.sha256(f.read_bytes()).hexdigest()
    return frozen


def main():
    frozen, failed = {}, {}
    for dom_dir in sorted(p for p in P.DATA.iterdir() if p.is_dir()):
        d = dom_dir.name
        for entry in read_json(dom_dir / "traces/selection.json")["domains"]:
            case = entry["domain"]
            try:
                frozen |= do_case(d, case)
            except Exception as e:  # 跑不起來的案例記下原因，照實報告，不跳過不說
                failed[f"{d}/{case}"] = f"{type(e).__name__}: {e}"
                (P.OUT / d / case).mkdir(parents=True, exist_ok=True)
                (P.OUT / d / case / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        print(d, "排完", flush=True)
    write_json(P.OUT / "frozen.json", frozen)
    write_json(P.OUT / "failed.json", failed)
    print("跑不起來：", len(failed), "案")


if __name__ == "__main__":
    main()
