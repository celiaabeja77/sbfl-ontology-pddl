# 【這支程式在做什麼】總開關：抄考題 → 排名 → 排完才對答案。哪一步失敗就停下來。
# 執行：python D:\sbfl_ontology_test_fi\run.py；結果在 results\report.md
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 固定雜湊種子，LOCM 每次結果才會一樣
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONHASHSEED="0")
for script in ("prepare.py", "check_same.py", "rank_fi.py", "evaluate_fi.py"):
    print("==", script, flush=True)
    if subprocess.run([sys.executable, "-B", str(HERE / script)], env=env).returncode:
        raise SystemExit(f"{script} 失敗，停止。")
