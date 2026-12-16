# 【這支程式在做什麼】用 Fast Downward 在「正確 Domain」上替每一題求計畫。
# 要用有裝 Fast Downward 的 Python 執行：experiments/depot_faults/.venv_upfd/Scripts/python.exe
# 已經有計畫的題目不會重算。
import sys
from pathlib import Path

from unified_planning.io import PDDLReader
from unified_planning.shortcuts import OneshotPlanner, get_environment

HERE = Path(__file__).resolve().parent
get_environment().credits_stream = None

# 可以只跑指定的 domain，例如 make_plans.py depot
for d in sys.argv[1:] or ["gripper", "ferry", "miconic", "blocks", "depot"]:
    out = HERE / "data" / d / "plans"
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for prob in sorted((HERE / "data" / d / "problems").glob("*.pddl")):
        path = out / f"{prob.stem}.plan"
        if not path.exists():
            p = PDDLReader().parse_problem(str(HERE / "domains" / f"{d}.pddl"), str(prob))
            with OneshotPlanner(name="fast-downward") as planner:
                r = planner.solve(p, timeout=60)
            # 解不出來就存空檔，後面會跳過
            steps = r.plan.actions if r.plan else []
            path.write_text("".join(f"({a.action.name} {' '.join(str(x) for x in a.actual_parameters)})\n" for a in steps),
                            encoding="utf-8", newline="\n")
        n += path.stat().st_size > 0
    print(d, n, "plans", flush=True)
