# 【這支程式在做什麼】共用的路徑。所有輸出都寫在這個資料夾；其他資料夾只讀不寫。
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # 不要在別的資料夾留下 __pycache__
# 固定雜湊種子，讓 LOCM 每次結果一樣（和原本的程式相同）
if os.environ.get("PYTHONHASHSEED") != "0":
    sys.stdout.flush()
    sys.exit(subprocess.run([sys.executable, "-B", *sys.argv], env=dict(os.environ, PYTHONHASHSEED="0")).returncode)

HERE = Path(__file__).resolve().parent
ROOT = Path(r"C:\Users\USER\Documents\ChatGPT\PDDL ontology")
sys.path.insert(1, str(ROOT / "sbfl_ontology_llm"))   # 借用：LOCM、取名字、讀 PDDL

OUT = HERE / "results"
TRACE_IDS = ["S1", "S2", "F1", "F2"]
# 小試只用這兩個 domain。兩個之前都看過結果，所以這不是公平考試，只是看 LOCM2 有沒有用。
DATA = {
    "blocks": ROOT / "sbfl_ontology_other_domains" / "data" / "blocks",
    "rovers": Path(r"D:\sbfl_ontology_test_fi\data\rovers"),
}
# 之前存好的草稿，用來確認這裡的 LOCM 和之前一模一樣
OLD_DRAFT = {
    "blocks": ROOT / "sbfl_ontology_other_domains" / "results" / "blocks",
    "rovers": Path(r"D:\sbfl_ontology_test_fi\results\rovers"),
}
