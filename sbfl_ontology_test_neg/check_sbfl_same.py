# 【這支程式在做什麼】確認照搬的 SBFL 沒抄錯：
# 把 rank_neg.sbfl() 設成「正例模式」（S 該成功、F 該失敗，不加新空位），
# 在公平測試的正例上重算，結果必須和 sbfl_ontology_test_fi 存好的 ranking_blind.csv 一模一樣。
# 不讀答案。
import csv
import sys

import neg_paths as P
from pddl_io import read_plan, read_problem
from rank_neg import sbfl
from tools_json import read_json

FI_TEST = P.ROOT / "sbfl_ontology_test_fi"
IDS = ["S1", "S2", "F1", "F2"]
# 「該不該成功」＝在正確 Domain 上會不會成功。正例的 4 條都是正確計畫，全部該成功；
# F1、F2 在錯誤 Domain 上跑不完，和該有的結果不同，所以算失敗。
EXPECT = [True, True, True, True]
RAN = [True, True, False, False]   # 在錯誤 Domain 上實際跑的結果，應該是這樣


def main():
    n, bad = 0, []
    for dom_dir in sorted(p for p in (FI_TEST / "data").iterdir() if p.is_dir()):
        tr = dom_dir / "traces"
        for entry in read_json(tr / "selection.json")["domains"]:
            case = entry["domain"]
            old = FI_TEST / "results" / dom_dir.name / case / "ranking_blind.csv"
            if not old.exists():   # 公平測試裡跑不起來的案例
                continue
            pp = [(read_plan(tr / "by_domain" / case / f"{t}.plan"),
                   read_problem(tr / "inputs/problems/all" / f"{case}__{t}.pddl")) for t in IDS]
            rows, ran = sbfl(case, dom_dir / "cases" / case / "domain.pddl", pp, EXPECT, new_slots=False)
            want = list(csv.DictReader(open(old, encoding="utf-8")))
            got = [{k: str(v) for k, v in r.items()} for r in rows]
            n += 1
            if got != want or ran != RAN:
                bad.append(f"{dom_dir.name}/{case}")
    print(f"比了 {n} 案，不一樣的：{bad or '沒有'}")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
