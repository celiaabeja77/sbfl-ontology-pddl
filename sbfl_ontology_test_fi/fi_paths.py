# 【這支程式在做什麼】共用的路徑。所有輸出都寫在這個資料夾；其他資料夾只讀不寫。
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # 不要在別的資料夾留下 __pycache__
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # repo 的最上層資料夾（不管下載到哪裡都能找到）
FI = ROOT / "fault_injection" / "output"  # 考試題目：fault_injection 主要組的正例
# （這個資料夾不在本 repo，要先下載 https://github.com/celiaabeja77/pddl-domain-fault-injection 到 fault_injection/）
# 借用的程式（只讀）：各版本的檢查、草稿和規則 1～5、SBFL、換 domain 測試的 SBFL 算法
for folder in (str(ROOT / "sbfl_ontology_v5"), str(ROOT / "sbfl_ontology_v4"), str(ROOT / "sbfl_ontology_v3"),
               str(ROOT / "sbfl_ontology_hier"), str(ROOT / "sbfl_ontology_locm"),
               str(ROOT / "sbfl_ontology_llm"), str(ROOT / "logistics_assertion_sbfl"),
               str(ROOT / "sbfl_ontology_other_domains")):
    sys.path.insert(1, folder)

DATA = HERE / "data"      # 從 fault_injection 抄過來的輸入（不含答案）
OUT = HERE / "results"    # 排名和成績
TRACE_IDS = ["S1", "S2", "F1", "F2"]
# 之前看過結果、或在 Lin 2025 測試集裡的 domain，要分開算
SEEN = {"miconic": "之前看過 Miconic 的結果", "freecell": "在 Lin 2025 測試集裡", "tidybot": "在 Lin 2025 測試集裡"}
