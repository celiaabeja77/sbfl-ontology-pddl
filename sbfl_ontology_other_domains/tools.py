# 【這支程式在做什麼】共用工具：連到原本的程式、讀寫 Domain、模擬執行計畫。
# 原本的資料夾只讀不寫。
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
# 原本的三個程式資料夾：LOCM 規則、草稿和規則 1～5、SBFL
for folder in ("logistics_assertion_sbfl", "sbfl_ontology_llm", "sbfl_ontology_locm"):
    sys.path.insert(0, str(ROOT / folder))
from pddl_io import _flat_lits, _typed, read_plan, read_problem, sexp  # noqa: E402

DOMAINS = ["gripper", "ferry", "miconic", "blocks", "depot"]
DATA, RES = HERE / "data", HERE / "results"
TRACE_IDS = ["S1", "S2", "F1", "F2"]


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# 讀 Domain，回傳 (檔頭各段, 動作)。每個動作的前提和效果都是一行一行的 (有沒有 not, 內容)
def load_domain(path):
    head, actions = [], {}
    for part in sexp(path)[1:]:
        if part[0] != ":action":
            head.append(part)
            continue
        kv = dict(zip(part[2::2], part[3::2]))
        actions[part[1]] = {"params": _typed(kv[":parameters"]), "raw_params": kv[":parameters"],
                            "precondition": _flat_lits(kv[":precondition"]), "effect": _flat_lits(kv[":effect"])}
    return head, actions


# 把 Domain 寫回檔案
def save_domain(path, head, actions):
    show = lambda x: "(" + " ".join(show(i) if isinstance(i, (list, tuple)) else i for i in x) + ")"  # noqa: E731
    line = lambda neg, lit: f"(not {show(lit)})" if neg else show(lit)  # noqa: E731
    out = ["(define " + " ".join(show(h) for h in head[:1])] + [" " + show(h) for h in head[1:]]
    for a, act in actions.items():
        out += [f" (:action {a} :parameters {show(act['raw_params'])}"]
        out += [f"  :{sec} (and {' '.join(line(*x) for x in act[sec])})" for sec in ("precondition", "effect")]
        out[-1] += ")"
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(out) + ")\n", encoding="utf-8", newline="\n")


# 沿著計畫執行 Domain。回傳 (有沒有成功, 嘗試過的動作, 真的執行的動作)。
# 成功＝每一步都能執行，而且最後達成目標。有一步不能執行就停下來。
def replay(actions, plan, problem):
    state, tried, done = set(problem["init"]), set(), set()
    for name, args in plan:
        act = actions[name]
        env = dict(zip([p for p, _ in act["params"]], args))
        ground = lambda lit: (lit[0],) + tuple(env[x] for x in lit[1:])  # noqa: E731
        tried.add(name)
        if any((ground(lit) in state) == neg for neg, lit in act["precondition"]):
            return False, tried, done
        # 先刪除再新增（PDDL 的規定）
        state -= {ground(lit) for neg, lit in act["effect"] if neg}
        state |= {ground(lit) for neg, lit in act["effect"] if not neg}
        done.add(name)
    return problem["goal"] <= state, tried, done
