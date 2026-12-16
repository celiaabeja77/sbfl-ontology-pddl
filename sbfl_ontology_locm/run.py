# 【這支程式在做什麼】
# 總開關，執行這一支就會跑完全部：
#   1. rank_lines.py     檢查錯誤 Domain、重新排名（不看正確答案）
#   2. evaluate_locm.py  對答案、算成績、寫報告
# 順序不能換：一定要先排完，才能對答案。哪一步失敗就停下來。
#
# 【執行方式】在專案資料夾輸入：python sbfl_ontology_locm/run.py
# 【結果】在 sbfl_ontology_locm/results/report.md
import os
import subprocess
import sys
from pathlib import Path

# HERE：這個資料夾
HERE = Path(__file__).resolve().parent
for script in ("rank_lines.py", "evaluate_locm.py"):
    # 印出現在跑到哪一支
    print("==", script, flush=True)
    # 執行這一支。-B：不產生暫存檔；PYTHONIOENCODING：讓中文正常顯示
    r = subprocess.run([sys.executable, "-B", str(HERE / script)], env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    # returncode 不是 0 代表失敗，停止
    if r.returncode:
        raise SystemExit(f"{script} 失敗，停止。")
