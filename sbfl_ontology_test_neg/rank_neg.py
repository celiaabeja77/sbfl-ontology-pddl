# 【這支程式在做什麼】考試：每一題反例做 SBFL → LOCM 建草稿 → 各版本的檢查 → 排名。不讀正確答案。
# 照搬 sbfl_ontology_test_fi/rank_fi.py，只改反例需要的地方（見 反例_要改什麼.md）：
#   1. SBFL 的「失敗」＝實際結果和該有的結果不同。反例 N1、N2 在錯誤 Domain 上跑得完，就算失敗。
#   2. 名單每個動作多兩種空位：前提空位、刪除效果空位（原本只有新增效果空位）。
#   3. 草稿只用成功計畫學，N1、N2 不給它學。分兩組：s2＝S1、S2；s4＝S1～S4。
#   4. 新的兩種空位不交給任何檢查，分數一律 (0, 0, 0)，只用 SBFL 排
#      （和公平測試處理「前提是否定」的行一樣；新規則誤報太多，已決定不用，見 反例_要改什麼.md 第 6 節）。
# 檢查和排名方法全部照搬 sbfl_ontology_test_fi/methods.py，一條都不改。
# 全部排完後存指紋 frozen.json，對答案時會檢查排名沒被改過。
# 執行：由 run.py 呼叫（要固定 PYTHONHASHSEED=0，LOCM 每次結果才會一樣）
import csv
import hashlib
import sys
import traceback

import neg_paths as P
import methods as M        # 公平測試的方法（照搬）
import ontology_build      # 原本的程式：LOCM 建草稿（不看錯誤 Domain 的前提和效果）
from pddl_io import read_domain_full, read_domain_signature, read_plan, read_problem
from src.assertion_coverage import count_spectrum   # 原本的程式：SBFL
from src.pddl_assertions import Assertion, extract_assertions
from src.ranking import rank_assertions
from tools import load_domain, replay   # 換 domain 測試的模擬器（照搬）
from tools_json import read_json, write_json

NEW_SLOTS = ("precondition_slot", "delete_effect_slot")


class Trace:
    """一條計畫在 SBFL 裡算成功還是失敗（格式和原本的 SBFL 相同）。"""
    def __init__(self, passed):
        self.passed = passed


def sbfl(case, domain_path, plans_problems, expect, new_slots=True):
    """
    照搬 sbfl_ontology_other_domains/rank_domains.py 的 sbfl()，改兩處：
      - passed ＝（實際跑不跑得完）是否等於（該不該跑得完）。正例照舊；反例跑得完就算失敗。
        【參考文獻】「測試結果和預期不同就算失敗」是一般軟體測試 SBFL 的定義（Jones & Harrold 2005；Abreu et al. 2007 Ochiai）。
      - new_slots＝True 時，每個動作多兩種空位。
        【自己的設計】前提空位：動作有嘗試執行就算用到（和前提一樣）；刪除效果空位：動作真的執行了才算用到（和效果一樣）。
    回傳 (SBFL 名單, 每條計畫實際跑不跑得完)。
    """
    dom = extract_assertions(domain_path.read_text(encoding="utf-8"))
    slots = [Assertion(f"{a}.add_effect_slot", a, "effect", 0, "add_effect_slot", "⊥") for a in dom.action_names]
    if new_slots:
        slots += [Assertion(f"{a}.precondition_slot", a, "precondition", 0, "precondition_slot", "⊥")
                  for a in dom.action_names]
        slots += [Assertion(f"{a}.delete_effect_slot", a, "effect", 0, "delete_effect_slot", "⊥")
                  for a in dom.action_names]
    items = list(dom.assertions) + slots
    _, actions = load_domain(domain_path)
    runs = [replay(actions, plan, prob) for plan, prob in plans_problems]
    cover = {x.assertion_id: tuple(int(x.action.lower() in (tried if x.section == "precondition" else done))
                                   for _, tried, done in runs) for x in items}
    traces = [Trace(ok == e) for (ok, _, _), e in zip(runs, expect)]
    return rank_assertions(case, items, count_spectrum(cover, traces)), [ok for ok, _, _ in runs]


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def do_case(v, d, case):
    out = P.OUT / v / d / case
    out.mkdir(parents=True, exist_ok=True)
    tr = P.DATA / d / "traces"
    path = P.DATA / d / "cases" / case / "domain.pddl"
    ids = P.SBFL_IDS + [t for t in P.DRAFT_IDS[v] if t not in P.SBFL_IDS]
    plans = {t: read_plan(tr / "by_domain" / case / f"{t}.plan") for t in ids}
    problems = {t: read_problem(tr / "inputs/problems/all" / f"{case}__{t}.pddl") for t in ids}
    # ── SBFL：S1、S2、N1、N2 ──
    rows, ran = sbfl(case, path, [(plans[t], problems[t]) for t in P.SBFL_IDS], [P.EXPECT[t] for t in P.SBFL_IDS])
    if ran != [True, True, True, True]:   # S 和 N 在錯誤 Domain 上都應該跑得完
        raise RuntimeError(f"重播結果和題目說的不同：{ran}")
    write_csv(out / "ranking_blind.csv", rows)
    # 不含新空位的名單，給照搬的檢查讀（它們不認得新空位）
    write_csv(out / "_old_slots" / case / "ranking_blind.csv",
              [r for r in rows if r["component_type"] not in NEW_SLOTS])
    # ── LOCM 建草稿：只用成功計畫 ──
    ontology_build.DATA, ontology_build.TR = P.DATA / d / "cases", tr
    ontology_build.TRACE_IDS = P.DRAFT_IDS[v]
    write_json(out / "ontology_base.json", ontology_build.build_case_full(case)["onto"])
    draft = read_json(out / "ontology_base.json")
    # ── 檢查（照搬；階層也只給它成功計畫）──
    preds, params = read_domain_signature(path)
    _, dom = read_domain_full(path)
    pos, neg = M.load_rows(out / "_old_slots", case, dom)
    new = [r for r in rows if r["component_type"] in NEW_SLOTS]
    for r in new:
        r["ochiai"], r["_part"], r["_lit"], r["_action"] = float(r["ochiai"]), "new_slot", None, r["action"].lower()
    dp = {t: plans[t] for t in P.DRAFT_IDS[v]}
    dq = {t: problems[t] for t in P.DRAFT_IDS[v]}
    flags, base, fixed = M.check(pos, draft, dom, dp, dq, preds, params)
    write_json(out / "flags.json", [{"assertion_id": r["assertion_id"], "literal": r["literal"],
                                     "rules": flags[r["assertion_id"]], "改過的動到固定的事": r["assertion_id"] in fixed}
                                    for r in pos if r["assertion_id"] in flags])
    write_json(out / "info.json", {"否定前提行數": len(neg), "新空位數": len(new), "候選行數": len(pos) + len(neg) + len(new),
                                   "有名字的類別": len(M.locm_rules.learn(draft)[1]),
                                   "全部類別": len({s["sort"] for s in draft["states"]})})
    # ── 排名 ──
    frozen = {}
    for m in M.LABEL:
        result, score = M.ranking(m, pos, neg + new, flags, base, fixed)
        f = out / f"ranking_{m}.csv"
        with open(f, "w", encoding="utf-8", newline="") as h:
            w = csv.writer(h)
            w.writerow(["assertion_id", "action", "literal", "ochiai", "位置錯誤", "其他可疑", "規則1～5分數",
                        "best_rank", "worst_rank", "expected_rank"])
            for r, b, wr in result:
                k = r["assertion_id"]
                w.writerow([k, r["action"], r["literal"], r["ochiai"], *score[k], b, wr, (b + wr) / 2])
        frozen[f"{v}/{d}/{case}/{f.name}"] = hashlib.sha256(f.read_bytes()).hexdigest()
    return frozen


def main():
    variants = sys.argv[1:] or list(P.DRAFT_IDS)
    for v in variants:
        frozen, failed = {}, {}
        for dom_dir in sorted(p for p in P.DATA.iterdir() if p.is_dir()):
            d = dom_dir.name
            for entry in read_json(dom_dir / "traces/selection.json")["domains"]:
                case = entry["domain"]
                try:
                    frozen |= do_case(v, d, case)
                except Exception as e:  # 跑不起來的案例記下原因，照實報告，不跳過不說
                    failed[f"{d}/{case}"] = f"{type(e).__name__}: {e}"
                    (P.OUT / v / d / case).mkdir(parents=True, exist_ok=True)
                    (P.OUT / v / d / case / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
            print(v, d, "排完", flush=True)
        write_json(P.OUT / v / "frozen.json", frozen)
        write_json(P.OUT / v / "failed.json", failed)
        print(v, "跑不起來：", len(failed), "案", flush=True)


if __name__ == "__main__":
    main()
