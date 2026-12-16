# 【這支程式在做什麼】共用的路徑，給這個資料夾的其他程式用。
# 原本的資料夾都在 C 槽，這裡只讀不寫；所有輸出都寫在這個資料夾的 results/ 裡。
import sys
from pathlib import Path

# 不要在原本的資料夾留下 __pycache__
sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
# 專案資料夾（C 槽）
ROOT = Path(r"C:\Users\USER\Documents\ChatGPT\PDDL ontology")
# 借用的程式：草稿和規則 1～5、LOCM 規則、上一版的兩個改動、SBFL
for folder in ("sbfl_ontology_hier", "sbfl_ontology_locm", "sbfl_ontology_llm", "logistics_assertion_sbfl"):
    sys.path.insert(1, str(ROOT / folder))

OUT = HERE / "results"
# Logistics 30 案
LOG_DATA = ROOT / "experiments" / "logistics_challenge_30_validated"
LOG_DRAFT = ROOT / "sbfl_ontology_llm" / "results"
LOG_SBFL = ROOT / "logistics_assertion_sbfl" / "results_add_effect_slots_2026-11-13" / "with_slots"
# 其他 5 個 domain 的 86 案（另一個 session 做的，案例在看結果之前就固定了）
OTHER = ROOT / "sbfl_ontology_other_domains"
DOMAINS = ["gripper", "ferry", "miconic", "blocks", "depot"]
TRACE_IDS = ["S1", "S2", "F1", "F2"]
