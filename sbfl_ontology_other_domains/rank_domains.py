# 【這支程式在做什麼】每案做：SBFL → LOCM 學草稿 → 規則 1～5 → LOCM 規則 → 排名。
# 方法全部用原本的程式，這裡只負責換資料。不讀正確答案。
# 全部排完後存指紋 frozen.json，對答案時會檢查排名沒被改過。
import csv
import hashlib
import math
import os
import subprocess
import sys

# 固定雜湊種子，讓 LOCM 每次結果一樣（和原本的程式相同）
if os.environ.get("PYTHONHASHSEED") != "0":
    sys.exit(subprocess.run([sys.executable, "-B", *sys.argv], env=dict(os.environ, PYTHONHASHSEED="0")).returncode)

from tools import DATA, DOMAINS, RES, TRACE_IDS, load_domain, read_json, replay, write_json
import locm_rules  # 原本的程式：LOCM 規則
import ontology_build  # 原本的程式：LOCM 學草稿
import rerank  # 原本的程式：規則 1～5
from pddl_io import read_domain_full, read_domain_signature, read_plan, read_problem
from rank_lines import METHODS, rank  # 原本的程式：五種方法、排名
from src.assertion_coverage import count_spectrum  # 原本的程式：SBFL
from src.pddl_assertions import Assertion, extract_assertions
from src.ranking import rank_assertions


# 一條計畫的執行結果（格式和原本的 SBFL 相同）
class Trace:
    def __init__(self, passed):
        self.passed = passed


# SBFL：看每一行被哪些計畫用到，算 Ochiai 分數。
# 前提：動作有嘗試執行就算用到。效果和空位：動作真的執行了才算用到。
def sbfl(case, domain_path, plans_problems):
    dom = extract_assertions(domain_path.read_text(encoding="utf-8"))
    slots = [Assertion(f"{a}.add_effect_slot", a, "effect", 0, "add_effect_slot", "⊥") for a in dom.action_names]
    items = list(dom.assertions) + slots
    _, actions = load_domain(domain_path)
    runs = [replay(actions, plan, prob) for plan, prob in plans_problems]
    cover = {x.assertion_id: tuple(int(x.action.lower() in (tried if x.section == "precondition" else done))
                                   for _, tried, done in runs) for x in items}
    traces = [Trace(ok) for ok, _, _ in runs]
    return rank_assertions(case, items, count_spectrum(cover, traces)), [ok for ok, _, _ in runs]


def main():
    frozen = {}
    for d in DOMAINS:
        # 讓原本的程式讀這個 domain 的資料
        tr = DATA / d / "traces"
        ontology_build.DATA, ontology_build.TR, rerank.SBFL = DATA / d / "cases", tr, RES / d
        for entry in read_json(tr / "selection.json")["domains"]:
            case, out = entry["domain"], RES / d / entry["domain"]
            out.mkdir(parents=True, exist_ok=True)
            path = DATA / d / "cases" / case / "domain.pddl"
            # ── SBFL ──
            pid = {t["trace_id"]: t["problem_id"].split("_", 1)[1] for t in entry["traces"]}
            data = [(read_plan(tr / "by_domain" / case / f"{t}.plan"),
                     read_problem(tr / "inputs/problems/all" / f"{pid[t]}.pddl")) for t in TRACE_IDS]
            rows, passed = sbfl(case, path, data)
            assert passed == [True, True, False, False], case
            with open(out / "ranking_blind.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, rows[0].keys())
                w.writeheader()
                w.writerows(rows)
            # ── LOCM 學草稿（不看錯誤 Domain 的前提和效果）──
            draft = ontology_build.build_case_full(case)["onto"]
            write_json(out / "ontology_base.json", draft)
            draft = read_json(out / "ontology_base.json")
            # ── 規則 1～5、LOCM 規則 ──
            _, params = read_domain_signature(path)
            _, dom = read_domain_full(path)
            rows = rerank.load_candidates(case, dom)
            base_plans, _ = rerank.reason(rows, draft, dom, True)
            found = locm_rules.violations(rows, draft, params)
            write_json(out / "violations.json", [{"assertion_id": r["assertion_id"], "literal": r["literal"],
                                                  "rules": found[r["assertion_id"]]} for r in rows if r["assertion_id"] in found])
            # 有哪些類別可以檢查（狀態都有名字）
            write_json(out / "checked_sorts.json", {"checked": len(locm_rules.learn(draft)[1]),
                                                    "all": len({s["sort"] for s in draft["states"]})})
            # ── 排名（和原本 rank_lines.py 一樣）──
            for name, use_sbfl, use_locm, use_base in METHODS:
                score = {r["assertion_id"]: (int(use_locm and r["assertion_id"] in found),
                                             len(base_plans.get(r["assertion_id"], [])) if use_base else 0) for r in rows}
                f = out / f"ranking_{name}.csv"
                with open(f, "w", encoding="utf-8", newline="") as h:
                    w = csv.writer(h)
                    w.writerow(["assertion_id", "literal", "ochiai", "違反LOCM規則", "規則1～5分數", "best_rank", "worst_rank"])
                    for r, best, worst in rank(rows, use_sbfl, score):
                        k = r["assertion_id"]
                        w.writerow([k, r["literal"], r["ochiai"], *score[k], best, worst])
                frozen[f"{d}/{case}/{f.name}"] = hashlib.sha256(f.read_bytes()).hexdigest()
        print(d, "排完", flush=True)
    write_json(RES / "frozen.json", frozen)


if __name__ == "__main__":
    main()
