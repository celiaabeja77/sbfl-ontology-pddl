# 【這支程式在做什麼】所有程式共用的路徑。
# 這個資料夾是「可以整包帶走」的版本：需要的東西都放在裡面，不讀外面的資料夾。
#   data/<domain>/<案例>/  每一題的輸入（從原本的資料夾複製來的）
#       domain.pddl          錯誤的 Domain（要找錯的對象）
#       ontology_base.json   從計畫學到的草稿（LOCM）。刪掉了用不到的 static_refuted，其他和原檔一樣
#       ranking_v5.csv       v5 的分數和名次（對照組，也是 SUMO 加分的起點）
#   answers/              正確答案。只有 evaluate_sumo.py 會讀，而且要在排名鎖住之後
#   lib/                  從原本的程式複製來的兩個工具（讀 PDDL、排名）
#   sumo_files/           SUMO 本體檔（從 GitHub ontologyportal/sumo 下載，commit 記在 commit.txt）
import sys
from pathlib import Path

sys.dont_write_bytecode = True        # 不要留下 __pycache__
HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE / "lib"))  # 讓 import pddl_io、rank_lines 找得到

SUMO = HERE / "sumo_files"
DATA = HERE / "data"
ANSWERS = HERE / "answers"
LLM_JOBS = HERE / "llm" / "jobs"         # 要問 LLM 的題目（每個 domain 一題）
LLM_CACHE = HERE / "llm" / "llm_cache"   # LLM 的回答（每次呼叫存一個 JSON）
OUT = HERE / "results"                   # 所有輸出都寫在這裡

# 分組和之前的報告一樣：
#   logistics：Logistics 30 題（手工做的錯誤）
#   fair178  ：6 個新 domain，自動注入錯誤，共 178 題
#   sep90    ：之前看過的 3 個 domain，分開算，共 90 題
SEEN = {"miconic", "freecell", "tidybot"}


def all_cases():
    """依序列出每一題：(組別, domain, 案例, 錯誤 Domain, 草稿, v5 的排名檔)"""
    for dom in sorted(p for p in DATA.iterdir() if p.is_dir()):
        group = "logistics" if dom.name == "logistics" else ("sep90" if dom.name in SEEN else "fair178")
        for c in sorted(p for p in dom.iterdir() if p.is_dir()):
            yield group, dom.name, c.name, c / "domain.pddl", c / "ontology_base.json", c / "ranking_v5.csv"
