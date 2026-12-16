# 【這支程式在做什麼】共用的路徑和讀檔工具，給這個資料夾的其他程式用。
# 只「讀」原本的資料夾，所有輸出都寫在這個資料夾的 results/ 裡。
import sys
from pathlib import Path

# 不要在原本的資料夾留下 __pycache__（Python 自動產生的暫存檔）
sys.dont_write_bytecode = True

# HERE：這個資料夾（sbfl_ontology_hier）
HERE = Path(__file__).resolve().parent
# LOCM 規則版的資料夾：借用它的讀檔工具、LOCM 規則、排名方法，不修改它
LOCM_DIR = HERE.parent / "sbfl_ontology_locm"
sys.path.insert(1, str(LOCM_DIR))
# 這行會順便把原本的 sbfl_ontology_llm 加進搜尋路徑
import common as LC  # noqa: E402

# 輸出的位置：這個資料夾自己的 results/
OUT = HERE / "results"
# 常用的東西直接拿出來
DATA, DRAFT_RES = LC.DATA, LC.DRAFT_RES
case_ids, load_inputs, load_draft = LC.case_ids, LC.load_inputs, LC.load_draft
read_json, write_json = LC.read_json, LC.write_json
# LOCM 規則版的結果，用來確認「現在最好的方法」成績有沒有算對
LOCM_RES = LOCM_DIR / "results"
