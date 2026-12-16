# 【這支程式在做什麼】找原因：給 LOCM 更多計畫，狀態名字會不會比較好？（只是診斷，不影響成績）
from tools import DATA, DOMAINS, HERE, read_plan, read_problem
import ontology_build as OB
from locm_patched import run_locm
from pddl_io import read_domain_signature

for d in DOMAINS:
    files = sorted((f for f in (DATA / d / "plans").glob("*.plan") if f.stat().st_size), key=lambda f: -len(read_plan(f)))
    preds, _ = read_domain_signature(HERE / "domains" / f"{d}.pddl")
    for n in (4, 10, len(files)):
        plans = [(f.stem, read_plan(f)) for f in files[:n]]
        probs = {f.stem: read_problem(DATA / d / "problems" / f"{f.stem}.pddl") for f in files[:n]}
        sorts = {}
        for (sort, _), r in OB.name_states(run_locm(plans), plans, probs, preds).items():
            sorts.setdefault(sort, []).append(r["name"] or "沒名字")
        print(d, f"{n} 條計畫：", sorts)
