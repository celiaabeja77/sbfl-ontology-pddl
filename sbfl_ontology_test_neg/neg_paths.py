# 【這支程式在做什麼】共用的路徑。所有輸出都寫在這個資料夾；其他資料夾只讀不寫。
# 照搬 sbfl_ontology_test_fi/fi_paths.py，改成讀反例的考題。
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # 不要在別的資料夾留下 __pycache__
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # repo 的最上層資料夾

# fault_injection 資料夾不在本 repo。預設找 repo 裡的 fault_injection/，
# 找不到就用環境變數 FAULT_INJECTION_DIR 指定位置。
FI_ROOT = Path(os.environ.get("FAULT_INJECTION_DIR", ROOT / "fault_injection"))
FI_NEG = FI_ROOT / "output_negative_with_S"   # 反例考題（已補 S1、S2）
FI_POS = FI_ROOT / "output"                   # 正例考題（只有誤報檢查會用）
SOURCES = FI_ROOT / "sources"                 # 參考計畫（補 S3、S4 用）

# 借用的程式（只讀）：和公平測試一樣
for folder in ("sbfl_ontology_v5", "sbfl_ontology_v4", "sbfl_ontology_v3", "sbfl_ontology_hier",
               "sbfl_ontology_locm", "sbfl_ontology_llm", "logistics_assertion_sbfl",
               "sbfl_ontology_other_domains", "sbfl_ontology_test_fi"):
    sys.path.insert(1, str(ROOT / folder))

DATA = HERE / "data"        # 從 fault_injection 抄過來的輸入（不含答案）
OUT = HERE / "results"      # 排名和成績
SBFL_IDS = ["S1", "S2", "N1", "N2"]          # SBFL 用的計畫：2 條成功＋2 條反例（和正例一樣 2＋2）
EXPECT = {"S1": True, "S2": True, "N1": False, "N2": False}   # 該不該成功＝在正確 Domain 上會不會成功（反例不會）
DRAFT_IDS = {"s2": ["S1", "S2"], "s4": ["S1", "S2", "S3", "S4"]}   # 草稿用的計畫：兩種都做
ALL_IDS = ["S1", "S2", "S3", "S4", "N1", "N2"]
# 和公平測試一樣分開算的 domain
SEEN = {"miconic": "之前看過 Miconic 的結果", "freecell": "在 Lin 2025 測試集裡", "tidybot": "在 Lin 2025 測試集裡"}


def need_fi():
    """確認找得到 fault_injection；找不到就清楚地停下來。"""
    if not FI_NEG.is_dir():
        raise SystemExit(f"找不到反例考題：{FI_NEG}\n"
                         "請把 fault_injection 放到 repo 最上層，或設定環境變數 FAULT_INJECTION_DIR。")
