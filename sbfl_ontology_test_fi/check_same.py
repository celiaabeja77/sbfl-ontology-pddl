# 【這支程式在做什麼】確認 methods.py 照搬得對：
# 用它重排「換 domain 測試」的 86 案，每一行的名次要和 v3、v4、v5 存的排名檔一模一樣。
# 這支程式不讀任何正確答案。
import csv
from pathlib import Path

import fi_paths as P
import methods as M
from pddl_io import read_domain_full, read_domain_signature, read_plan, read_problem
from tools_json import read_json

OTHER = P.ROOT / "sbfl_ontology_other_domains"
# 方法 → (存好的資料夾, 檔名)
OLD = {"sbfl": (str(P.ROOT / "sbfl_ontology_v3"), "sbfl"), "base": (str(P.ROOT / "sbfl_ontology_v3"), "base"),
       "locm": (str(P.ROOT / "sbfl_ontology_v3"), "now"), "hier": (str(P.ROOT / "sbfl_ontology_v3"), "prev"),
       "v3": (str(P.ROOT / "sbfl_ontology_v3"), "all"), "v4": (str(P.ROOT / "sbfl_ontology_v5"), "v4"),
       "v5_keep": (str(P.ROOT / "sbfl_ontology_v5"), "v5_fix_static"), "v5_drop": (str(P.ROOT / "sbfl_ontology_v5"), "v5")}


def main():
    n = 0
    for d in ("gripper", "ferry", "miconic", "blocks", "depot"):
        tr = OTHER / "data" / d / "traces"
        for entry in read_json(tr / "selection.json")["domains"]:
            case = entry["domain"]
            pid = {t["trace_id"]: t["problem_id"].split("_", 1)[1] for t in entry["traces"]}
            plans = {t: read_plan(tr / "by_domain" / case / f"{t}.plan") for t in P.TRACE_IDS}
            problems = {t: read_problem(tr / "inputs/problems/all" / f"{pid[t]}.pddl") for t in P.TRACE_IDS}
            path = OTHER / "data" / d / "cases" / case / "domain.pddl"
            preds, params = read_domain_signature(path)
            _, dom = read_domain_full(path)
            draft = read_json(OTHER / "results" / d / case / "ontology_base.json")
            pos, neg = M.load_rows(OTHER / "results" / d, case, dom)
            flags, base, fixed = M.check(pos, draft, dom, plans, problems, preds, params)
            for m, (folder, name) in OLD.items():
                mine = {r["assertion_id"]: (b, w) for r, b, w in M.ranking(m, pos, neg, flags, base, fixed)[0]}
                old = {r["assertion_id"]: (int(r["best_rank"]), int(r["worst_rank"]))
                       for r in csv.DictReader(open(Path(folder) / "results" / d / case / f"ranking_{name}.csv", encoding="utf-8"))}
                if mine != old:
                    raise SystemExit(f"不一樣：{d}/{case} {m}")
            n += 1
    print("86 案 × 8 種方法，名次全部一樣：", n, "案")


if __name__ == "__main__":
    main()
