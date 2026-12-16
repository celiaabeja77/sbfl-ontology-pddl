# 【這支程式在做什麼】
# 放共用的路徑和讀檔工具，給其他程式用，不會單獨執行。
# 只「讀」原本的資料夾（sbfl_ontology_llm 等），所有輸出都寫在這個資料夾裡。
import json
import sys
from pathlib import Path

# 不要在原本的資料夾留下 __pycache__（Python 自動產生的暫存檔）
sys.dont_write_bytecode = True

# HERE：這個資料夾（sbfl_ontology_locm）
HERE = Path(__file__).resolve().parent
# ORIGINAL：原本的程式資料夾
ORIGINAL = HERE.parent / "sbfl_ontology_llm"
# 讓 Python 找得到原本的程式，下面才能 import 來用
sys.path.insert(0, str(ORIGINAL))
# DATA：30 案的資料夾（每案的錯誤 Domain）；TR：範例計畫的資料夾；case_ids：列出所有案例編號
from paths import DATA, TR, case_ids  # noqa: E402
from paths import RES as DRAFT_RES  # noqa: E402  原本的結果（裡面有 LOCM 學出的草稿）
# 讀 PDDL 檔的工具：讀 predicate 和動作的名稱與參數、讀計畫、讀初始狀態和目標
from pddl_io import read_domain_signature, read_plan, read_problem  # noqa: E402

# OUT：結果要寫到哪裡
OUT = HERE / "results"
# 每案的 4 條範例計畫：S1、S2 是成功的，F1、F2 是失敗的
TRACE_IDS = ["S1", "S2", "F1", "F2"]


# 讀一個案例可以用的資料：範例計畫、初始狀態和目標、predicate 和動作的名稱與參數。
# 不讀錯誤 Domain 的前提和效果，也不讀正確答案。
# （LOCM 版排名時只用到最後的 params）
def load_inputs(case):
    # selection.json 記錄每一案用了哪些計畫，以及每條計畫對應哪個問題
    sel = read_json(TR / "selection.json")
    # 找出這一案的紀錄
    entry = next(d for d in sel["domains"] if d["domain"] == case)
    # pid：計畫編號 → 問題編號
    pid = {t["trace_id"]: t["problem_id"] for t in entry["traces"]}
    plans, problems = {}, {}
    for tid in TRACE_IDS:
        # 讀計畫（動作序列）
        plans[tid] = read_plan(TR / "by_domain" / case / f"{tid}.plan")
        # 問題編號用第一個底線切成兩段：資料夾_檔名
        split, name = pid[tid].split("_", 1)
        # 讀這條計畫的初始狀態和目標
        problems[tid] = read_problem(TR / "inputs" / "problems" / split / f"{name}.pddl")
    # preds：有哪些 predicate；params：每個動作有哪些參數，例如 unload-truck → [?obj, ?truck, ?loc]
    preds, params = read_domain_signature(DATA / case / "domain.pddl")
    return plans, problems, preds, params


# 讀原本學好的草稿（LOCM 的結果，不用 LLM）。
# 這裡會用到草稿裡的：
#   action_param_sorts：每個動作的參數是哪一類
#   states            ：LOCM 學到的狀態、狀態名字、有沒有命名成功
#   actions           ：草稿裡的動作
def load_draft(case):
    return read_json(DRAFT_RES / case / "ontology_base.json")


# 讀 JSON 檔
def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# 寫 JSON 檔。資料夾不存在就先建立；ensure_ascii=False 讓中文正常顯示
def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
