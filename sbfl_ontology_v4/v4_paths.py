# 【這支程式在做什麼】共用的路徑。這一版建立在 sbfl_ontology_v3 上，v3 和其他借用的資料夾都只讀不寫。
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # 不要在別的資料夾留下 __pycache__
HERE = Path(__file__).resolve().parent
V3 = HERE.parent / "sbfl_ontology_v3"
sys.path.insert(1, str(V3))
import v3_paths as P3  # noqa: E402  v3 的路徑（會再加入其他借用的程式資料夾）

ROOT, LOG_DATA, LOG_DRAFT, LOG_SBFL = P3.ROOT, P3.LOG_DATA, P3.LOG_DRAFT, P3.LOG_SBFL
OTHER, DOMAINS, TRACE_IDS = P3.OTHER, P3.DOMAINS, P3.TRACE_IDS
OUT = HERE / "results"
