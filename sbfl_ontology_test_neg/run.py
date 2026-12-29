# 【這支程式在做什麼】總開關：抄考題 → 確認 SBFL 照搬沒錯 → 排名 → 排完才對答案。哪一步失敗就停下來。
# 執行（fault_injection 不在 repo 裡時，先設定它的位置）：
#   PowerShell：$env:FAULT_INJECTION_DIR = "C:\...\fault_injection"; python sbfl_ontology_test_neg\run.py
# 結果在 results\report.md
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 固定雜湊種子，LOCM 每次結果才會一樣
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONHASHSEED="0")
for script in ("prepare.py", "check_sbfl_same.py", "rank_neg.py", "evaluate_neg.py"):
    print("==", script, flush=True)
    if subprocess.run([sys.executable, "-B", str(HERE / script)], env=env).returncode:
        raise SystemExit(f"{script} 失敗，停止。")
