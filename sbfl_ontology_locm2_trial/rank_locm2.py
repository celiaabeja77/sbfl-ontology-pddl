# 【這支程式在做什麼】把 LOCM2 的草稿接上排名，和 LOCM 的草稿用同一套方法排。不讀正確答案。
#
# 排法：照公平測試的 v5（關掉唯一狀態），直接借用 sbfl_ontology_test_fi/methods.py，一條都不改。
#   同一案排兩次，只差在草稿：draft_locm.json（原本的 LOCM）和 draft_locm2.json（LOCM2）。
# SBFL 第 1 階段：讀之前存好的 ranking_blind.csv，不重算（先抄一份到這裡，原本的資料夾不寫任何東西）。
# 檢查用到的計畫：S1、S2、F1、F2 四條，和原本一樣。
#
# 確認：用 LOCM 草稿排出來的，要和之前存好的 v5 排名一模一樣（名次逐行比），不一樣就停下來。
# 全部排完存指紋 rank_frozen.json，對答案時會檢查排名沒被改過。
# 執行：python sbfl_ontology_locm2_trial/rank_locm2.py（要先跑完 build_drafts.py）
import csv
import hashlib
import json
import shutil

import trial_paths as P  # 一定要第一個 import（固定雜湊種子）
import sys
sys.path.insert(1, str(P.ROOT / "sbfl_ontology_test_fi"))
import fi_paths  # noqa: E402,F401  加上公平測試借用的資料夾（只讀）
import methods as M  # noqa: E402  公平測試的排法（照搬，不改）
from pddl_io import read_domain_full, read_domain_signature, read_plan, read_problem  # noqa: E402

M_KEY = "v5_drop"   # v5 正式版：關掉唯一狀態
# 之前存好的 SBFL 名單，和之前存好的 v5 排名（拿來確認 LOCM 草稿排出來一樣）
OLD_SBFL = {"blocks": P.ROOT / "sbfl_ontology_other_domains" / "results" / "blocks",
            "rovers": P.ROOT / "sbfl_ontology_test_fi" / "results" / "rovers"}
OLD_V5 = {"blocks": (P.ROOT / "sbfl_ontology_v5" / "results" / "blocks", "ranking_v5.csv"),
          "rovers": (P.ROOT / "sbfl_ontology_test_fi" / "results" / "rovers", "ranking_v5_drop.csv")}


def read_csv(path):
    return list(csv.DictReader(open(path, encoding="utf-8")))


def rank_case(d, case, draft_name):
    folder = P.DATA[d]
    tr = folder / "traces"
    sel = json.loads((tr / "selection.json").read_text(encoding="utf-8"))
    pid = {t["trace_id"]: t["problem_id"] for t in next(x for x in sel["domains"] if x["domain"] == case)["traces"]}
    plans = {t: read_plan(tr / "by_domain" / case / f"{t}.plan") for t in P.TRACE_IDS}
    problems = {t: read_problem(tr / "inputs" / "problems" / pid[t].split("_", 1)[0] / f"{pid[t].split('_', 1)[1]}.pddl")
                for t in P.TRACE_IDS}
    path = folder / "cases" / case / "domain.pddl"
    preds, params = read_domain_signature(path)
    _, dom = read_domain_full(path)
    sbfl_dir = P.OUT / d / "_sbfl"
    pos, neg = M.load_rows(sbfl_dir, case, dom)
    draft = json.loads((P.OUT / d / case / f"{draft_name}.json").read_text(encoding="utf-8"))
    flags, base, fixed = M.check(pos, draft, dom, plans, problems, preds, params)
    result, score = M.ranking(M_KEY, pos, neg, flags, base, fixed)
    out = P.OUT / d / case / f"ranking_v5_{draft_name.replace('draft_', '')}.csv"
    with open(out, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        w.writerow(["assertion_id", "action", "literal", "ochiai", "位置錯誤", "其他可疑", "規則1～5分數",
                    "best_rank", "worst_rank", "expected_rank"])
        for r, b, wr in result:
            k = r["assertion_id"]
            w.writerow([k, r["action"], r["literal"], r["ochiai"], *score[k], b, wr, (b + wr) / 2])
    flag_out = P.OUT / d / case / f"flags_{draft_name.replace('draft_', '')}.json"
    flag_out.write_text(json.dumps({k: v for k, v in flags.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def main():
    frozen = {}
    for d in P.DATA:
        cases = [x["domain"] for x in json.loads((P.DATA[d] / "traces" / "selection.json").read_text(encoding="utf-8"))["domains"]]
        for case in cases:
            # SBFL 名單抄一份到這裡（原本的資料夾只讀）
            (P.OUT / d / "_sbfl" / case).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(OLD_SBFL[d] / case / "ranking_blind.csv", P.OUT / d / "_sbfl" / case / "ranking_blind.csv")
            for name in ("draft_locm", "draft_locm2"):
                f = rank_case(d, case, name)
                frozen[f"{d}/{case}/{f.name}"] = hashlib.sha256(f.read_bytes()).hexdigest()
            # 確認：LOCM 草稿排出來和之前的 v5 一樣
            old_dir, old_name = OLD_V5[d]
            new = {r["assertion_id"]: (r["best_rank"], r["worst_rank"]) for r in read_csv(P.OUT / d / case / "ranking_v5_locm.csv")}
            old = {r["assertion_id"]: (r["best_rank"], r["worst_rank"]) for r in read_csv(old_dir / case / old_name)}
            if new != old:
                raise SystemExit(f"{d}/{case}：LOCM 草稿排出來和之前的 v5 不一樣，停止")
        print(d, len(cases), "案排完；LOCM 草稿的排名和之前的 v5 一模一樣", flush=True)
    (P.OUT / "rank_frozen.json").write_text(json.dumps(frozen, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
