# 【這支程式在做什麼】把 fault_injection 的考題抄成原本程式讀得懂的格式。
# 只抄錯誤 Domain、4 條計畫和 4 個題目。答案（case.json）不抄，排名時完全讀不到。
#
# 抄完的樣子（和 sbfl_ontology_other_domains/data 一樣）：
#   data/<domain>/cases/<案例>/domain.pddl
#   data/<domain>/traces/by_domain/<案例>/S1.plan …
#   data/<domain>/traces/inputs/problems/all/<案例>__S1.pddl …
#   data/<domain>/traces/selection.json   哪條計畫配哪個題目
import json
import shutil

import fi_paths as P


def main():
    total = 0
    for dom_dir in sorted(p for p in P.FI.iterdir() if p.is_dir()):
        d = dom_dir.name
        cases = sorted(p for p in dom_dir.iterdir() if p.is_dir())
        if not cases:  # childsnack 沒有合格的案例
            continue
        out, entries = P.DATA / d, []
        for c in cases:
            (out / "cases" / c.name).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(c / "domain.pddl", out / "cases" / c.name / "domain.pddl")
            (out / "traces/by_domain" / c.name).mkdir(parents=True, exist_ok=True)
            (out / "traces/inputs/problems/all").mkdir(parents=True, exist_ok=True)
            for t in P.TRACE_IDS:
                shutil.copyfile(c / "traces" / f"{t}.plan", out / "traces/by_domain" / c.name / f"{t}.plan")
                shutil.copyfile(c / "traces" / f"{t}_problem.pddl", out / "traces/inputs/problems/all" / f"{c.name}__{t}.pddl")
            entries.append({"domain": c.name, "traces": [{"trace_id": t, "problem_id": f"all_{c.name}__{t}"}
                                                         for t in P.TRACE_IDS]})
        (out / "traces/selection.json").write_text(json.dumps({"domains": entries}, indent=1), encoding="utf-8")
        total += len(cases)
        print(d, len(cases), "案")
    print("共", total, "案")


if __name__ == "__main__":
    main()
