# 【這支程式在做什麼】總開關：先排名，排完才對答案。執行：python D:\sbfl_ontology_v4\run.py
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for script in ("rank_v4.py", "evaluate_v4.py"):
    print("==", script, flush=True)
    if subprocess.run([sys.executable, "-B", str(HERE / script)], env=dict(os.environ, PYTHONIOENCODING="utf-8")).returncode:
        raise SystemExit(f"{script} 失敗，停止。")
