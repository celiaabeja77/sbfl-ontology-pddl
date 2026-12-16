# 【這支程式在做什麼】總開關：先排名，排完才對答案。哪一步失敗就停下來。
# 執行方式：python sbfl_ontology_hier/run.py；結果在 sbfl_ontology_hier/results/report.md
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for script in ("rank_hier.py", "evaluate_hier.py"):
    print("==", script, flush=True)
    r = subprocess.run([sys.executable, "-B", str(HERE / script)], env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    if r.returncode:
        raise SystemExit(f"{script} 失敗，停止。")
