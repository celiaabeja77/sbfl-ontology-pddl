# 【這支程式在做什麼】共用的路徑。這一版建立在 sbfl_ontology_v4 上，v4、v3 和其他借用的資料夾都只讀不寫。
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # 不要在別的資料夾留下 __pycache__
HERE = Path(__file__).resolve().parent
V4 = HERE.parent / "sbfl_ontology_v4"
sys.path.insert(1, str(V4))
import v4_paths as P4  # noqa: E402  v4 的路徑（會再加入 v3 和其他借用的程式資料夾）

ROOT, LOG_DATA, LOG_DRAFT, LOG_SBFL = P4.ROOT, P4.LOG_DATA, P4.LOG_DRAFT, P4.LOG_SBFL
OTHER, DOMAINS, TRACE_IDS = P4.OTHER, P4.DOMAINS, P4.TRACE_IDS
OUT = HERE / "results"
