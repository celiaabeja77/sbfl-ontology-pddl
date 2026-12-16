"""共用路徑與雜湊種子。

PYTHONHASHSEED：macq LOCM 內部用 set，未命名狀態的參數順序會隨 Python 雜湊種子改變
（已命名／靜態條目與排名不受影響）。LLM 子任務 A 的 arg_order 與 prompt 依賴這個順序，
所以本資料夾所有程式固定 PYTHONHASHSEED=0；沒設定時會用同樣參數重新啟動自己。

SOL_RESULTS / SOL_CACHE 環境變數只供流程測試把輸出導到別處，正式執行不要設定。
"""
# 【這支程式在做什麼】集中管理所有檔案路徑，其他程式都從這裡拿路徑。
import os
import subprocess
import sys
from pathlib import Path

# HERE：這支程式所在的資料夾；ROOT：整個專案的資料夾
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
# 30 個案例的資料（錯誤 Domain、problem、計畫）
DATA = ROOT / "experiments" / "logistics_challenge_30_validated"
# 範例計畫的資料夾（每案 2 條成功、2 條失敗）
TR = DATA / "traces" / "official_2success_2failure"
# 第 1 階段 SBFL 已經算好的排名，直接讀、不重算
SBFL = ROOT / "logistics_assertion_sbfl" / "results_add_effect_slots_2026-11-13" / "with_slots"
# 模型設定檔（用哪個模型、溫度、種子等）
PILOT_CONFIG = ROOT / "pddl_llm_pilot" / "config" / "models.json"
# 輸出位置：RES 放結果，CACHE 放每次 LLM 呼叫的紀錄
RES = Path(os.environ.get("SOL_RESULTS", HERE / "results"))
CACHE = Path(os.environ.get("SOL_CACHE", HERE / "llm_cache"))
# Python 雜湊種子固定為 0（原因見最上面的說明）
HASH_SEED = "0"


# 確認雜湊種子是 0；不是的話，用正確的種子重新啟動目前這支程式。
# 為什麼需要：Python 的 set 每次執行順序可能不同，會讓 LOCM 學出的參數順序跟著變。
def ensure_hash_seed():
    if os.environ.get("PYTHONHASHSEED") != HASH_SEED:
        env = dict(os.environ, PYTHONHASHSEED=HASH_SEED)
        sys.stdout.flush()
        sys.exit(subprocess.run([sys.executable] + sys.argv, env=env).returncode)


# 回傳 30 個案例的編號，例如 ["H08", "H15", ...]
def case_ids():
    import json
    sel = json.loads((TR / "selection.json").read_text(encoding="utf-8"))
    return [d["domain"] for d in sel["domains"]]
