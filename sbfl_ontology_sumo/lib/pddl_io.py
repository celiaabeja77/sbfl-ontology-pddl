"""PDDL / plan 讀取工具。

建構階段（build.py）只允許呼叫：
  read_domain_signature  -> 只回傳 :predicates 與各動作名稱、:parameters
  read_problem           -> :objects、:init、:goal
  read_plan              -> 動作序列
read_domain_full 只給 evaluate.py 使用（讀正確 Domain 與錯誤 Domain 的 assertion）。
"""
# 【這支程式在做什麼】負責讀檔：把 PDDL 檔和計畫檔轉成 Python 好處理的格式。
import re
from pathlib import Path


# 把文字切成一個個單位，並去掉註解、轉成小寫。
# 例："(at ?x ?y)" → ["(", "at", "?x", "?y", ")"]
def _tokenize(text):
    text = re.sub(r";[^\n]*", "", text)
    return re.findall(r"\(|\)|[^\s()]+", text.lower())


# 依照括號把單位組成巢狀的 list。
# 例："(and (a) (b))" → [["and", ["a"], ["b"]]]
def _parse(tokens):
    stack, cur = [], []
    for t in tokens:
        # 遇到左括號：先把目前的內容存起來，開始新的一層
        if t == "(":
            stack.append(cur)
            cur = []
        # 遇到右括號：這一層結束，放回上一層
        elif t == ")":
            done = cur
            cur = stack.pop()
            cur.append(done)
        else:
            cur.append(t)
    return cur


# 讀一個 PDDL 檔，回傳解析好的內容
def sexp(path):
    return _parse(_tokenize(Path(path).read_text(encoding="utf-8")))[0]


# 把 (and ...) 攤平成一條一條的 literal，並標記是不是 (not ...)。
# 例：(and (a) (not (b))) → [(False, ("a",)), (True, ("b",))]，True 代表有 not
def _flat_lits(e):
    if not e:
        return []
    if e[0] == "and":
        return [x for sub in e[1:] for x in _flat_lits(sub)]
    if e[0] == "not":
        return [(True, tuple(e[1]))]
    return [(False, tuple(e))]


# 只留下參數（開頭是 ? 的），去掉型別
def _params(plist):
    return [p for p in plist if p.startswith("?")]


# 建構草稿時用的讀檔方式：只拿名稱和參數，刻意不拿前提和效果，
# 這樣草稿就不可能偷看到錯誤 Domain 的內容。
def read_domain_signature(path):
    """只取 :predicates 與動作名稱/參數；precondition 與 effect 直接丟棄，不回傳。"""
    d = sexp(path)
    preds, actions = {}, {}
    for part in d[2:]:
        if part[0] == ":predicates":
            for p in part[1:]:
                preds[p[0]] = len(_params(p[1:]))
        elif part[0] == ":action":
            kv = dict(zip(part[2::2], part[3::2]))
            actions[part[1]] = _params(kv.get(":parameters", []))
    return preds, actions


# 整理帶型別的參數（Logistics 沒有型別，所以型別都是 None）
def _typed(plist):
    """['?a', '?b', '-', 't', '?c'] -> [('?a', 't'), ('?b', 't'), ('?c', None)]"""
    out, pending, i = [], [], 0
    while i < len(plist):
        tok = plist[i]
        if tok == "-" and i + 1 < len(plist):
            t = plist[i + 1]
            t = " ".join(t) if isinstance(t, list) else t
            out += [(p, t) for p in pending]
            pending, i = [], i + 2
            continue
        if isinstance(tok, str) and tok.startswith("?"):
            pending.append(tok)
        i += 1
    return out + [(p, None) for p in pending]


# 給 LLM 看的「詞彙」就是從這裡來的：predicate 和動作的名稱與參數，一樣不含前提和效果。
def read_domain_vocab(path):
    """LLM 補充模組用：:types、:predicates（名稱、參數名、型別）、動作名稱與 :parameters（含型別）。
    與 read_domain_signature 一樣，precondition 與 effect 直接丟棄，不回傳。"""
    d = sexp(path)
    types, preds, actions = [], {}, {}
    for part in d[2:]:
        if part[0] == ":types":
            types = [t for t in part[1:] if isinstance(t, str) and t != "-"]
        elif part[0] == ":predicates":
            for p in part[1:]:
                preds[p[0]] = _typed(p[1:])
        elif part[0] == ":action":
            kv = dict(zip(part[2::2], part[3::2]))
            actions[part[1]] = _typed(kv.get(":parameters", []))
    return {"types": types, "predicates": preds, "actions": actions}


# 讀完整的 Domain（含前提和效果）。兩個地方會用到：
#   rerank.py   讀「錯誤 Domain」，它是被診斷的對象，要拿來和草稿比對
#   evaluate.py 讀「正確 Domain」，用來對答案
# 建構草稿和 LLM 的程式都不會呼叫這個函式。
def read_domain_full(path):
    """評估專用：回傳每個動作的 pre / add / del（以參數位置表示）。"""
    d = sexp(path)
    preds, actions = {}, {}
    for part in d[2:]:
        if part[0] == ":predicates":
            for p in part[1:]:
                preds[p[0]] = len(_params(p[1:]))
        elif part[0] == ":action":
            kv = dict(zip(part[2::2], part[3::2]))
            params = _params(kv.get(":parameters", []))
            # 參數改用位置表示，這樣名稱不同也能比對。
            # 例：drive-truck 的 (at ?truck ?loc-from) → ("at", (0, 1))
            idx = {p: i for i, p in enumerate(params)}

            def conv(lit):
                return (lit[0], tuple(idx[a] for a in lit[1:]))

            pre = [(neg, conv(l)) for neg, l in _flat_lits(kv.get(":precondition", []))]
            eff = [(neg, conv(l)) for neg, l in _flat_lits(kv.get(":effect", []))]
            # pre＝前提，pre_neg＝否定前提，add＝新增效果，del＝刪除效果
            actions[part[1]] = {
                "params": params,
                "pre": {l for neg, l in pre if not neg},
                "pre_neg": {l for neg, l in pre if neg},
                "add": {l for neg, l in eff if not neg},
                "del": {l for neg, l in eff if neg},
            }
    return preds, actions


# 讀 problem 檔：有哪些物件、初始狀態（init）、目標（goal）
def read_problem(path):
    p = sexp(path)
    objects, init, goal = [], set(), set()
    for part in p[2:]:
        if part[0] == ":objects":
            objects = [o for o in part[1:] if o != "-"]
        elif part[0] == ":init":
            init = {tuple(f) for f in part[1:]}
        elif part[0] == ":goal":
            goal = {f for neg, f in _flat_lits(part[1]) if not neg}
    return {"objects": objects, "init": init, "goal": goal}


# 讀計畫檔，每一行是一個動作。
# 例："(load-truck p1 t1 l10)" → ("load-truck", ("p1", "t1", "l10"))
def read_plan(path):
    steps = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith(";"):
            continue
        toks = re.findall(r"[^\s()]+", line.lower())
        steps.append((toks[0], tuple(toks[1:])))
    return steps
