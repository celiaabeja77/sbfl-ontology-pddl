# 【這支程式在做什麼】共用的路徑。所有輸出都寫在這個資料夾，其他資料夾只讀不寫。
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # 不要在別的資料夾留下 __pycache__
HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
FI_HOME = HERE.parent / "sbfl_ontology_test_fi"   # 新的 268 案（草稿、SBFL 都用那邊存好的）
V5_HOME = HERE.parent / "sbfl_ontology_v5"      # Logistics 和其他 86 案的 v5
sys.path.insert(1, str(FI_HOME))
import fi_paths as FI  # noqa: E402
sys.path.insert(1, str(V5_HOME))
import v5_paths as P5  # noqa: E402

TRACE_IDS = FI.TRACE_IDS
