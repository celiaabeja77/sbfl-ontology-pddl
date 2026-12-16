# 【這支程式在做什麼】總開關：產生錯誤 Domain → 排名 → 對答案。
# 題目和計畫已經存在 data/ 裡，要重做先執行 make_problems.py 和 make_plans.py。
import os
import subprocess
import sys
from pathlib import Path

for script in ("check_sbfl.py", "make_cases.py", "rank_domains.py", "evaluate_domains.py"):
    print("==", script, flush=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONHASHSEED="0")
    if subprocess.run([sys.executable, "-B", str(Path(__file__).resolve().parent / script)], env=env).returncode:
        raise SystemExit(f"{script} 失敗，停止。")
