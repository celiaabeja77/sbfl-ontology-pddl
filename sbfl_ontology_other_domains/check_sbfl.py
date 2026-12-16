# 【這支程式在做什麼】檢查這裡的 SBFL 有沒有寫對：
# 拿 Logistics 30 案重算，應該要和原本存好的 SBFL 分數、名次完全一樣。
import csv

import rank_domains as rd
from tools import TRACE_IDS, read_json, read_plan, read_problem
from paths import DATA, SBFL, TR

bad = 0
for entry in read_json(TR / "selection.json")["domains"]:
    case = entry["domain"]
    data = []
    for t in entry["traces"]:
        split, name = t["problem_id"].split("_", 1)
        data.append((read_plan(TR / "by_domain" / case / f"{t['trace_id']}.plan"),
                     read_problem(TR / "inputs/problems" / split / f"{name}.pddl")))
    mine, _ = rd.sbfl(case, DATA / case / "domain.pddl", data)
    old = {r["assertion_id"]: r for r in csv.DictReader(open(SBFL / case / "ranking_blind.csv", encoding="utf-8"))}
    same = len(mine) == len(old) and all(
        abs(float(old[r["assertion_id"]]["ochiai"]) - r["ochiai"]) < 1e-9
        and (int(old[r["assertion_id"]]["best_rank"]), int(old[r["assertion_id"]]["worst_rank"])) == (r["best_rank"], r["worst_rank"])
        for r in mine)
    bad += not same
    if not same:
        print(case, "不同")
print("Logistics 30 案，SBFL 和原本不同的有", bad, "案")
