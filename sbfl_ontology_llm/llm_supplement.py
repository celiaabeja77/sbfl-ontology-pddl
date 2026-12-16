"""在 Ontology 建構階段加入 LLM 補充（不讀真值、不讀錯誤 Domain 的 pre/effect）。

子任務 A：為非 LLM 方法「未命名」或「不確定」的 LOCM 狀態選 predicate 與參數順序，或判定不對應任何 predicate。
子任務 B（消融）：逐動作檢查「靜態」前提，LLM 只能建議剔除（keep / drop），不能新增。

LLM 不能改動非 LLM 方法已確定的條目（已命名、靜態）；B 只能把靜態條目標成「LLM剔除」。
靜態 predicate 集合仍用非 LLM 命名結果計算，LLM 命名不影響它。

LLM 看得到的資訊（§2.2）：錯誤 Domain 的 :types / :predicates（名稱、參數、型別）與動作名稱、:parameters；
4 條計畫的動作序列（標成 plan 1～4，不標成功／失敗）；problem 的 :objects/:init/:goal 推得的已知事實；
非 LLM Ontology 中由以上資訊推得的內容（LOCM 狀態、sort、param_sorts、出現位置、投票表、平手、刪去法候選、
同 sort 已命名狀態、元數相符的候選 predicate、靜態前提與支持次數）。

用法：
  python llm_supplement.py                       呼叫 Ollama（沒有快取的才呼叫）
  python llm_supplement.py --offline             只用 llm_cache/，缺快取就停止
  python llm_supplement.py --anonymize           名稱全部換成無意義代號（污染對照）
  python llm_supplement.py --export-prompts      只把 prompt 寫成文字檔，不呼叫 LLM
"""
# 【這支程式在做什麼】草稿建好之後，讓 LLM 補充草稿。一個案例的流程（見 run_case）：
#   1. 重新建一次非 LLM 的草稿
#   2. 子任務 A（命名）：每個「未命名／不確定」的狀態問一次 → 驗證答案 → 合格才採用
#   3. 子任務 B（剔除）：每個有靜態前提的動作問一次 → 答 drop 的才剔除
#   4. 產生三個版本的草稿：llmA（只命名）、llmB（只剔除）、llmAB（兩者）
#
# 【重要】改動任何會送給 LLM 的英文文字，prompt 就變了，原本的快取會對不上，要重新問 LLM。
import argparse
import copy
import hashlib
import itertools
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paths import CACHE, DATA, PILOT_CONFIG, RES, case_ids, ensure_hash_seed  # noqa: E402

ensure_hash_seed()

import ontology_build as OB  # noqa: E402
from pddl_io import read_domain_vocab  # noqa: E402

# 條目的標籤（前四個是非 LLM 的結果，後兩個是 LLM 改過的）
UNNAMED, UNCERTAIN, NAMED, STATIC = "未命名", "不確定", "已命名", "靜態"
LLM_NAMED, LLM_DROPPED = "LLM命名", "LLM剔除"
PLAN_LABEL = {"S1": "plan 1", "S2": "plan 2", "F1": "plan 3", "F2": "plan 4"}  # 不透露哪些計畫失敗
# 每個狀態給 LLM 看幾個實例：最多 5 個，最少 3 個
MAX_INSTANCES = 5
MIN_INSTANCES = 3

# 子任務 A 的回答格式，LLM 只能照這個格式回答：
#   decision    name（命名）或 no_predicate（不對應任何 predicate）
#   predicate   選了哪個 predicate
#   arg_order   參數怎麼排
#   confidence、rationale  信心和理由（只留紀錄，不影響採不採用）
SCHEMA_A = {
    "type": "object",
    "properties": {
        "state_id": {"type": "string"},
        "decision": {"type": "string", "enum": ["name", "no_predicate"]},
        "predicate": {"type": ["string", "null"]},
        "arg_order": {"type": "array", "items": {"type": "integer"}},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "rationale": {"type": "string"},
    },
    "required": ["state_id", "decision", "predicate", "arg_order", "confidence", "rationale"],
}
# 子任務 B 的回答格式：每條靜態前提回答 keep（保留）或 drop（剔除）
SCHEMA_B = {
    "type": "object",
    "properties": {
        "action": {"type": "string"},
        "decisions": {"type": "array", "items": {
            "type": "object",
            "properties": {"literal": {"type": "string"},
                           "verdict": {"type": "string", "enum": ["keep", "drop"]},
                           "rationale": {"type": "string"}},
            "required": ["literal", "verdict", "rationale"]}},
    },
    "required": ["action", "decisions"],
}

# 模板英文刻意避開 Logistics 的 predicate 名（如 in、at）與領域字詞，兩種模式用同一套模板
# 給 LLM 的角色說明，A 和 B 共用
SYSTEM = ("You help build a symbolic model of a planning domain from example plans. "
          "You only see the vocabulary of the domain (predicate and action signatures), example plans, "
          "and facts known from the initial states and goals of their problems. "
          "Reply with one JSON object that follows the requested schema.")


# ======================================================================= 名稱（匿名化）
# 匿名時，prompt 裡不能出現這些領域字詞（一出現就停止執行）
DOMAIN_WORDS = ["truck", "airplane", "plane", "aircraft", "package", "parcel", "location", "loc", "city",
                "airport", "logistics", "cargo", "vehicle", "load", "unload", "drive", "fly", "deliver",
                "delivery", "transport", "depot", "freight", "shipment", "obj", "strips"]
# 匿名代號的開頭：predicate 用 pr1、pr2…，動作用 act1、act2…
PREFIX = {"pred": "pr", "act": "act", "type": "ty", "obj": "o", "var": "?v"}


# 負責名稱轉換。一般版：名稱照原樣輸出。匿名版：airport 會變成 pr3 這類代號，
# 用來檢查 LLM 是不是只靠名字的意思在猜。
class Namer:
    """--anonymize 時：predicate→pr*、動作→act*、型別→ty*、物件→o*、參數→?v*（編號順序以種子打亂）。
    不匿名時是恆等對應。匿名時 leaks() 檢查送出的文字有沒有原名或領域字詞。"""

    def __init__(self, vocab, objects, on, seed):
        self.on = on
        preds, acts, types = sorted(vocab["predicates"]), sorted(vocab["actions"]), sorted(vocab["types"])
        objs = sorted(set(objects))
        # 匿名版：先打亂順序再編號，避免編號洩漏原本的字母順序
        if on:
            rng = random.Random(seed)
            for lst in (preds, acts, types, objs):
                rng.shuffle(lst)

        # 產生「原名 → 代號」的對照表
        def codes(names, prefix):
            return {n: (f"{prefix}{i + 1}" if on else n) for i, n in enumerate(names)}

        self.p, self.a = codes(preds, PREFIX["pred"]), codes(acts, PREFIX["act"])
        self.t, self.o = codes(types, PREFIX["type"]), codes(objs, PREFIX["obj"])
        # 動作的參數（ap）和 predicate 的參數（pp）名稱也要換
        self.ap = {a: {x: (f"{PREFIX['var']}{j + 1}" if on else x) for j, (x, _) in enumerate(ps)}
                   for a, ps in vocab["actions"].items()}
        self.pp = {p: {x: (f"{PREFIX['var']}{j + 1}" if on else x) for j, (x, _) in enumerate(ps)}
                   for p, ps in vocab["predicates"].items()}
        # 反查表：把 LLM 回答的代號換回原名
        self._back_p = {v.lower(): k for k, v in self.p.items()}
        # 一般版到這裡就結束；以下是匿名版專用的檢查
        if not on:
            return
        originals = ({n.lower() for n in list(self.p) + list(self.a) + list(self.t) + list(self.o)}
                     | {x.lower().lstrip("?") for m in list(self.ap.values()) + list(self.pp.values()) for x in m})
        code_words = ({c.lower() for c in list(self.p.values()) + list(self.a.values()) + list(self.t.values())
                       + list(self.o.values())}
                      | {c.lower().lstrip("?") for m in list(self.ap.values()) + list(self.pp.values())
                         for c in m.values()})
        # 代號不能剛好和原名或領域字詞一樣
        clash = code_words & (originals | set(DOMAIN_WORDS))
        if clash:
            raise SystemExit(f"[anonymize] 代號和原名重複：{sorted(clash)}")
        # 組成搜尋式，之後用來掃描 prompt 有沒有洩漏原名
        words = sorted(originals | set(DOMAIN_WORDS), key=len, reverse=True)
        self._re = re.compile(r"(?<![a-z0-9_])\??(" + "|".join(re.escape(w) for w in words) + r")s?(?![a-z0-9_])")

    # 以下幾個小函式：把原名換成 prompt 裡要顯示的名稱
    def pred(self, p):
        return self.p[p]

    def act(self, a):
        return self.a[a]

    def obj(self, o):
        return self.o.get(o, o)

    def aparam(self, a, x):
        return self.ap[a][x]

    def typ(self, t):
        return self.t.get(t, t)

    # 把 LLM 回答的 predicate 換回原名；查不到就回傳 None
    def back_pred(self, code):
        return self._back_p.get(str(code).strip().lower())

    # 檢查文字有沒有洩漏原名，回傳洩漏的字
    def leaks(self, text):
        if not self.on:
            return []
        return sorted({m.group(1) for m in self._re.finditer(text.lower())})

    # 輸出「代號 → 原名」對照表，會存成 anon_mapping.json
    def mapping(self):
        inv = lambda d: {v: k for k, v in d.items()}  # noqa: E731
        return {"predicates": inv(self.p), "actions": inv(self.a), "types": inv(self.t), "objects": inv(self.o),
                "action_parameters": {self.a[a]: inv(m) for a, m in self.ap.items()},
                "predicate_parameters": {self.p[p]: inv(m) for p, m in self.pp.items()}}


# ======================================================================= 共用文字
# 把 predicate 或動作寫成一行，例如 (drive-truck ?truck ?loc-from ?loc-to ?city)
def sig(name, params, N, kind):
    out = [N.pred(name) if kind == "pred" else N.act(name)]
    for x, t in params:
        v = N.pp[name][x] if kind == "pred" else N.aparam(name, x)
        out.append(f"{v} - {N.typ(t)}" if t else v)
    return "(" + " ".join(out) + ")"


# prompt 的「詞彙」段落：predicate 和動作的名稱與參數，沒有前提和效果
def vocab_text(vocab, N):
    L = []
    if vocab["types"]:
        L.append("Types: " + ", ".join(sorted(N.typ(t) for t in vocab["types"])))
    L.append("Predicates:")
    L += sorted(f"  {sig(p, ps, N, 'pred')}" for p, ps in vocab["predicates"].items())
    L.append("Actions:")
    L += sorted(f"  {sig(a, ps, N, 'act')}" for a, ps in vocab["actions"].items())
    return "\n".join(L)


# 把一個動作寫成文字，例如 (load-truck p0 t1 l10)
def step_text(name, args, N):
    return "(" + " ".join([N.act(name)] + [N.obj(o) for o in args]) + ")"


# prompt 的「範例計畫」段落：4 條計畫的動作序列，不寫哪條成功、哪條失敗
def plans_text(plans, N):
    L = []
    for tid, plan in plans:
        L.append(f"{PLAN_LABEL[tid].capitalize()}:")
        L += [f"  {i + 1}. {step_text(a, args, N)}" for i, (a, args) in enumerate(plan)]
    return "\n".join(L)


# 把一個事實寫成文字，例如 (airport l10)
def fact_text(fact, N):
    return "(" + " ".join([N.pred(fact[0])] + [N.obj(o) for o in fact[1:]]) + ")"


# ======================================================================= 子任務 A
# 列出每一類（sort）有哪些物件
def sort_objects(locm):
    by = defaultdict(list)
    for name, s in locm["sorts"].items():
        tid, o = name.split("__", 1)
        by[s].append((tid, o))
    return by


# 列出某個狀態會出現在哪些動作的前面或後面
def appearances(locm, st):
    out = []
    for (a, pos), info in sorted(locm["aps"].items()):
        if info["sort"] != st[0]:
            continue
        for side in ("start", "end"):
            if info[side] == st[1]:
                out.append((a, pos - 1, side, [i for _, i in info[f"{side}_binding"]]))
    return out


def tracked_positions(naming, sort):
    """非 LLM 結果中，同 sort 已命名且順序已定的狀態，被追蹤物件放的位置。"""
    return {r["perms"][0].index(0) for st, r in naming.items()
            if st[0] == sort and r["name"] and len(r["perms"]) == 1}


# 某一次出現時，牽涉的物件有哪些已知為真或為假的事實
def known_facts(o, preds, stepobjs, problems):
    res = []
    objs = list(dict.fromkeys(o["objs"]))
    for p in sorted(preds):
        for tup in itertools.permutations(objs, preds[p]):
            v = OB.known_value((p,) + tup, tup, o, stepobjs, problems)
            if v is not None:
                res.append(((p,) + tup, v))
    return res


def pick_instances(occs, preds, stepobjs, problems):
    """有已知事實的出現優先；輪流從不同計畫取，最多 5 個，不足 3 個時用沒有已知事實的補。"""
    order = {t: i for i, t in enumerate(PLAN_LABEL)}
    # rich＝有已知事實的實例，poor＝沒有的
    rich, poor = defaultdict(list), []
    for o in sorted(occs, key=lambda o: (order[o["trace"]], o["step"], o["side"])):
        kf = known_facts(o, preds, stepobjs, problems)
        (rich[o["trace"]].append((o, kf)) if kf else poor.append((o, kf)))
    picked = []
    # 輪流從每條計畫各拿一個，直到滿 5 個
    while len(picked) < MAX_INSTANCES and any(rich.values()):
        for t in sorted(rich, key=order.get):
            if rich[t] and len(picked) < MAX_INSTANCES:
                picked.append(rich[t].pop(0))
    while len(picked) < MIN_INSTANCES and poor:
        picked.append(poor.pop(0))
    return picked


# 把問 LLM 需要的資訊集中成一包：投票結果、候選、出現位置、實例等
def state_context(st, r, full):
    locm, naming, plans, problems, preds = full["locm"], full["naming"], full["plans"], full["problems"], full["preds"]
    occ, stepobjs, by_trace = OB.collect_occurrences(locm, plans)
    keys = sorted(r["params"])
    return {
        "st": st, "id": f"sort{st[0]}_state{st[1]}", "status": r["status"], "method": r["method"],
        "arity": r["arity"], "param_sorts": [r["params"][k] for k in keys],
        "votes": r["votes"], "tie": r.get("tie"), "elim": r.get("elim_candidates"),
        "perms": [tuple(p) for p in r["perms"]], "name": r["name"],
        "candidates": sorted(p for p, ar in preds.items() if ar == r["arity"]),
        "tracked_positions": tracked_positions(naming, st[0]),
        "same_sort": sorted((st2, r2["name"], [tuple(p) for p in r2["perms"]]) for st2, r2 in naming.items()
                            if st2[0] == st[0] and st2 != st and r2["name"]),
        "appearances": appearances(locm, st),
        "instances": pick_instances(occ.get(st, []), preds, stepobjs, problems),
        "n_occ": r["n_occ"], "by_trace": by_trace,
    }


# 把參數順序寫成文字，例如 [1, 0] → "x1 x0"
def xs(order):
    return " ".join(f"x{i}" for i in order)


# 組出子任務 A 的 prompt，問 LLM：這個狀態該叫什麼名字？
def prompt_A(ctx, full, vocab, N):
    act_params = full["act_params"]
    sort = ctx["st"][0]
    objs = sort_objects(full["locm"])
    # 段落 1、2：詞彙、範例計畫
    L = ["## Vocabulary", vocab_text(vocab, N), "", "## Example plans", plans_text(full["plans"], N), ""]
    # 段落 3：LOCM 分出來的物件種類
    L += ["## Object kinds learned from the plans",
          "Objects are grouped into kinds by the action parameter positions where they appear, "
          "and each kind has a learned state machine (LOCM). State names such as sort3_state0 are "
          "only identifiers."]
    for s in sorted(objs):
        ex = [f"{N.obj(o)} ({PLAN_LABEL[t]})" for t, o in objs[s][:6]]
        L.append(f"  Kind {s}: {len(objs[s])} object(s) over the 4 plans, e.g. " + ", ".join(ex))
    # 段落 4：要命名的狀態，以及它出現在哪些動作前後
    L += ["", f"## State to name: {ctx['id']}",
          f"Objects of kind {sort} pass through this state. State variables: x0 = the tracked object (kind {sort})"
          + "".join(f", x{i + 1} = an object of kind {ps}" for i, ps in enumerate(ctx["param_sorts"])) + "."]
    L.append("The tracked object is within this state:")
    for a, pos, side, bind in sorted(ctx["appearances"], key=lambda x: (N.act(x[0]), x[1], x[2])):
        ps = act_params[a]
        b = "; ".join(f"x{i + 1} = {N.aparam(a, ps[j]) if j is not None else 'not bound'}" for i, j in enumerate(bind))
        L.append(f"  - right {'before' if side == 'start' else 'after'} {N.act(a)} "
                 f"(tracked object = {N.aparam(a, ps[pos])}{'; ' + b if b else ''})")
    # 同一類物件中，已經命名好的其他狀態
    if ctx["same_sort"]:
        L.append(f"Other named states of kind {sort} (from the non-LLM method):")
        for st2, name, perms in ctx["same_sort"]:
            L.append(f"  - sort{st2[0]}_state{st2[1]}: " + " or ".join(f"({N.pred(name)} {xs(p)})" for p in perms))
    if ctx["tracked_positions"]:
        L.append("For these states the tracked object x0 is argument number "
                 + " or ".join(str(p + 1) for p in sorted(ctx["tracked_positions"])) + " of the fact.")
    # 段落 5：實例（這個狀態出現時，有哪些已知的事實）
    L += ["", "## Instances (facts known from initial states and goals; only known values are listed)"]
    if not ctx["instances"]:
        L.append("  No instance with a known fact.")
    for k, (o, kf) in enumerate(ctx["instances"], 1):
        step = ctx["by_trace"][o["trace"]][o["step"]]
        L.append(f"  {k}. {PLAN_LABEL[o['trace']]}, right {'before' if o['side'] == 'start' else 'after'} step "
                 f"{o['step'] + 1} {step_text(step[0], step[1], N)}: "
                 + ", ".join(f"x{i} = {N.obj(v)}" for i, v in enumerate(o["objs"])))
        tr = sorted(fact_text(f, N) for f, v in kf if v)
        fa = sorted(fact_text(f, N) for f, v in kf if not v)
        L.append("     known true: " + (", ".join(tr) if tr else "none"))
        L.append("     known false: " + (", ".join(fa[:20]) + (" ..." if len(fa) > 20 else "") if fa else "none"))
    # 段落 6：投票表（每個候選成立幾次、不成立幾次）
    L += ["", f"## Vote table over all {ctx['n_occ']} occurrences "
              f"(predicates with {ctx['arity']} argument(s) = 1 + number of state parameters)"]
    votes = sorted(((p, perm, t, f) for (p, perm), (t, f) in ctx["votes"].items() if t or f),
                   key=lambda x: (-x[2], x[3], N.pred(x[0]), x[1]))
    if not ctx["candidates"]:
        L.append(f"  No predicate of the vocabulary has {ctx['arity']} argument(s).")
    elif not votes:
        L.append("  No candidate fact was ever known true or false.")
    for p, perm, t, f in votes:
        L.append(f"  ({N.pred(p)} {xs(perm)}): known true {t} time(s), known false {f} time(s)")
    L.append("Predicates with matching number of arguments: "
             + (", ".join(sorted(N.pred(p) for p in ctx["candidates"])) or "none"))
    # 投票平手時，要求 LLM 從平手的候選中選一個。
    # 注意：這句和下面「可以回答 no_predicate」互相矛盾，是這次命名出錯的原因之一。
    if ctx["tie"]:
        L.append("Non-LLM result: the vote is tied between " + ", ".join(sorted(N.pred(p) for p in ctx["tie"]))
                 + "; your answer must be one of them.")
    if ctx["elim"]:
        L.append("Non-LLM result: elimination left several candidates: "
                 + ", ".join(sorted(N.pred(p) for p in ctx["elim"])) + "; your answer must be one of them.")
    # 名字已定、只差參數順序的狀態
    if ctx["status"] == UNCERTAIN:
        L.append(f"Non-LLM result: named {N.pred(ctx['name'])}, but the argument order is undecided between "
                 + " / ".join(f"[{', '.join(map(str, p))}]" for p in ctx["perms"]) + "; choose one of them.")
    # 段落 7：題目和回答格式
    L += ["", "## Task",
          f"Which single fact, using one predicate of the vocabulary, holds for the tracked object while it is "
          f"within state {ctx['id']}?",
          "arg_order gives, for each argument of the predicate from first to last, the number of the state "
          "variable that fills it (0 = x0, the tracked object; 1 = x1; ...). Example: [1, 0] means (predicate x1 x0).",
          "A fact known false for some occurrence cannot be the answer.",
          'If no predicate of the vocabulary describes this state, answer with decision "no_predicate", '
          "predicate null and an empty arg_order.",
          "Answer with JSON only:",
          '{"state_id": "' + ctx["id"] + '", "decision": "name" or "no_predicate", "predicate": "..." or null, '
          '"arg_order": [...], "confidence": "high" or "medium" or "low", "rationale": "one or two sentences"}']
    return "\n".join(L)


# 驗證 LLM 的命名答案，不合格就作廢。
def validate_A(ans, ctx, preds, N):
    """回傳 (決定, 失敗原因 list, 警告 list)。決定：{"decision": "name", "predicate", "arg_order"} 或 no_predicate。"""
    warn = []
    # 不是 JSON → 作廢
    if not isinstance(ans, dict):
        return None, ["無法解析 JSON"], warn
    if str(ans.get("state_id", "")).strip() != ctx["id"]:
        warn.append("state_id 與題目不符")
    dec = ans.get("decision")
    # LLM 說「不對應任何 predicate」→ 可以接受，這個狀態維持未命名
    if dec == "no_predicate":
        return {"decision": "no_predicate"}, [], warn
    if dec != "name":
        return None, ["decision 不是 name 或 no_predicate"], warn
    # 檢查 1：predicate 要真的存在
    pred = N.back_pred(ans.get("predicate") or "")
    if pred is None or pred not in preds:
        return None, ["predicate 不存在"], warn
    bad = []
    # 檢查 2：參數個數要相符
    if preds[pred] != ctx["arity"]:
        return None, ["predicate 元數 ≠ 1＋狀態參數數"], warn
    # 檢查 3：參數順序要合法
    order = ans.get("arg_order")
    if not (isinstance(order, list) and all(isinstance(i, int) and not isinstance(i, bool) for i in order)
            and sorted(order) == list(range(ctx["arity"]))):
        return None, ["arg_order 不是合法排列"], warn
    order = tuple(order)
    # 檢查 4：不能和已知事實矛盾（投票表的「不成立」要是 0 次）
    t, f = ctx["votes"].get((pred, order), (0, 0))
    if f > 0:
        bad.append("投票表 false 票 > 0（和已知 init/goal 矛盾）")
    # 檢查 5：被追蹤物件的位置，要和同類的其他狀態一致
    if ctx["tracked_positions"] and order.index(0) not in ctx["tracked_positions"]:
        bad.append("被追蹤物件位置和同 sort 已命名狀態不一致")
    # 檢查 6：平手時，只能從平手的候選裡選
    if ctx["tie"] and pred not in ctx["tie"]:
        bad.append("不在投票平手名單內")
    # 檢查 7：刪去法有留下候選時，只能從候選裡選
    if ctx["elim"] and pred not in ctx["elim"]:
        bad.append("不在刪去法候選內")
    # 檢查 8：只差順序的狀態，名字不能換
    if ctx["status"] == UNCERTAIN and (pred != ctx["name"] or order not in ctx["perms"]):
        bad.append("和非 LLM 已定的名字或候選順序不符")
    # 檢查 4～8 有任何一項不通過 → 作廢
    if bad:
        return None, bad, warn
    return {"decision": "name", "predicate": pred, "arg_order": list(order)}, [], warn


# 把通過驗證的命名寫進草稿。
def apply_A(onto, decisions):
    by_id = {s["id"]: s for s in onto["states"]}
    notes = []
    for sid, d in decisions.items():
        s = by_id[sid]
        # 沒被採用（LLM 說不對應，或驗證沒過）→ 只留紀錄，草稿不變
        if not d["adopted"]:
            s["llm_decision"] = d["decision"]
            if d["decision"] == "rejected":
                s["llm_rejected_reasons"] = d["reasons"]
            continue
        pred, order = d["predicate"], d["arg_order"]
        old_perms = [list(p) for p in s.get("perms", [])]
        # 採用 → 更新這個狀態的名字和標籤
        s.update(name=pred, status=LLM_NAMED, method="LLM", perms=[order], llm_confidence=d["confidence"],
                 llm_rationale=d["rationale"], llm_cache_file=d["cache_file"])
        # LLM 選了靜態 predicate 時只留註記，不會擋下來。
        # 這次的 airport 就是這樣通過的；方向 1 要補上的檢查就在這裡。
        if pred in onto["static_predicates"]:
            s["llm_notes"] = [f"LLM 命名的 {pred} 在靜態 predicate 集合中（靜態集合仍依非 LLM 命名計算，未改動）"]
        skipped = 0
        # 把所有動作裡用到這個狀態的條目，都換成新名字
        for a, act in onto["actions"].items():
            params = act["parameters"]
            for key in ("requires", "adds", "deletes"):
                kept, seen = [], set()
                for e in act[key]:
                    if e.get("state") == sid:
                        if e["status"] == UNNAMED:
                            new = [e["alternatives_idx"][0][p] for p in order]
                        elif e["status"] == UNCERTAIN:
                            new = e["alternatives_idx"][old_perms.index(order)]
                        else:  # 參數缺失：沒有可用的參數綁定，維持原狀
                            skipped += 1
                            new = None
                        if new is not None:
                            e.update(predicate=pred, alternatives_idx=[new],
                                     alternatives=[[params[i] if i is not None and i < len(params) else "?"
                                                    for i in new]], status=LLM_NAMED)
                    # 換名後完全重複的條目只留一條。標籤不同不算重複，
                    # 所以「LLM命名」的 airport 會和「靜態」的 airport 同時存在（正確條數因此變多，但 Recall 不變）。
                    k = (e["predicate"], json.dumps(e["alternatives_idx"]), e["status"])
                    if k in seen:  # 和建構時一樣去除重複條目
                        notes.append(f"{a} {key} 重複條目 {e['predicate']} 已合併")
                        continue
                    seen.add(k)
                    kept.append(e)
                act[key] = kept
        if skipped:
            s.setdefault("llm_notes", []).append(f"{skipped} 個參數缺失的條目維持原狀")
        onto["sort_states"].setdefault(str(s["sort"]), []).append(
            {"predicate": pred, "tracked_pos": order.index(0), "state": sid, "method": "LLM"})
    onto["llm_named_state_predicates"] = sorted({s["name"] for s in onto["states"] if s["status"] == LLM_NAMED})
    return notes


# ======================================================================= 子任務 B
# 把條目寫成文字給 LLM 看
def lit_display(a, e, N, params):
    return "(" + " ".join([N.pred(e["predicate"])] + [N.aparam(a, params[i]) for i in e["alternatives_idx"][0]]) + ")"


# 統一格式再比對（去括號、轉小寫），避免空格或大小寫造成誤判
def norm_lit(s):
    return " ".join(re.findall(r"[^\s()]+", str(s).lower()))


# 組出子任務 B 的 prompt，問 LLM：這個動作的哪些靜態前提只是巧合？
def prompt_B(a, act, full, vocab, N):
    params = act["parameters"]
    # 這個動作的所有靜態前提
    statics = [e for e in act["requires"] if e["status"] == STATIC]
    # 這個動作在 4 條計畫裡的每一次執行
    execs = [(tid, i, args) for tid, plan in full["plans"] for i, (name, args) in enumerate(plan) if name == a]
    L = ["## Vocabulary", vocab_text(vocab, N), "", "## Example plans", plans_text(full["plans"], N), "",
         f"## Action {sig(a, vocab['actions'][a], N, 'act')}",
         f"Executions of {N.act(a)} across the 4 plans ({len(execs)}):"]
    L += [f"  {PLAN_LABEL[t]}, step {i + 1}: {step_text(a, args, N)}" for t, i, args in execs]
    # LOCM 已經確定的條目：給 LLM 看，但不能改
    learned = []
    for key, word in (("requires", "requires"), ("adds", "adds"), ("deletes", "deletes")):
        for e in act[key]:
            if e["status"] == NAMED:
                learned.append(f"  {word} {lit_display(a, e, N, params)}")
    if learned:
        L += ["Learned from the object state machines (non-LLM, not up for discussion):"] + sorted(learned)
    # 列出靜態前提。每條都是「N 次中 N 次成立」，因為只要有一次不成立，建構時就淘汰了
    L += ["", "## Static conditions learned by intersecting initial states",
          "The predicates below never change during the plans. Each condition held, for every execution of "
          f"{N.act(a)} listed above, as a fact of the initial state of that plan:"]
    L += sorted(f"  {lit_display(a, e, N, params)}   held for {e.get('executions', e['support'])} of "
                f"{e.get('executions', e['support'])} execution(s), {e['support']} plan(s)" for e in statics)
    # 題目：每條回答 keep 或 drop，不能新增
    L += ["", "## Task",
          "Some of these conditions may hold only by coincidence of these 4 plans, and are not needed by the "
          "action itself. For each condition answer \"keep\" if the action should require it, or \"drop\" if it "
          "is not necessary given the meaning of the action. You cannot add conditions.",
          "Copy each condition exactly as written above. Answer with JSON only:",
          '{"action": "' + N.act(a) + '", "decisions": [{"literal": "(...)", "verdict": "keep" or "drop", '
          '"rationale": "one sentence"}]}']
    return "\n".join(L), statics


# 驗證 LLM 的剔除答案。
def validate_B(ans, a, statics, N, params):
    """回傳 ({條目 index: (verdict, rationale)}, 問題 list)。沒提到的條目一律 keep。"""
    issues = []
    # 不是合格的 JSON → 全部保留
    if not isinstance(ans, dict) or not isinstance(ans.get("decisions"), list):
        return {}, ["無法解析 JSON"]
    if str(ans.get("action", "")).strip().lower() != N.act(a).lower():
        issues.append("action 與題目不符")
    # 對照表：條目的文字 → 第幾條
    index = {norm_lit(lit_display(a, e, N, params)): i for i, e in enumerate(statics)}
    out = {}
    for d in ans["decisions"]:
        if not isinstance(d, dict):
            issues.append("decisions 內有非物件")
            continue
        # LLM 寫了清單裡沒有的條目 → 忽略，所以 LLM 沒辦法新增
        i = index.get(norm_lit(d.get("literal", "")))
        if i is None:
            issues.append(f"literal 不在清單內：{d.get('literal')}")
            continue
        v = d.get("verdict")
        if v not in ("keep", "drop"):
            issues.append(f"verdict 不合法：{v}")
            continue
        # 同一條的答案前後矛盾 → 保留
        if i in out and out[i][0] != v:
            issues.append(f"同一條件答案矛盾：{d.get('literal')}，保留 keep")
            out[i] = ("keep", "答案矛盾，保留")
            continue
        out[i] = (v, d.get("rationale", ""))
    return out, issues


# 把 LLM 說 drop 的靜態前提標成「LLM剔除」。條目還在檔案裡，只是之後的規則不再使用。
def apply_B(onto, decisions):
    for a, recs in decisions.items():
        statics = [e for e in onto["actions"][a]["requires"] if e["status"] == STATIC]
        for i, rec in recs.items():
            if rec["verdict"] == "drop":
                statics[i].update(status=LLM_DROPPED, llm_rationale=rec["rationale"], llm_cache_file=rec["cache_file"])


# ======================================================================= LLM 呼叫與快取
# 從 LLM 的回答中取出 JSON。依序試：原文 → 去掉 ``` 標記 → 取第一個 { 到最後一個 }
def extract_json_object(raw):
    """同 pddl_llm_pilot/scripts/common.py：去掉 Markdown 圍欄後找第一個 JSON 物件。"""
    cands = [raw.strip()]
    fenced = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
    if fenced != cands[0]:
        cands.append(fenced.strip())
    i, j = raw.find("{"), raw.rfind("}")
    if 0 <= i < j:
        cands.append(raw[i:j + 1])
    errs = []
    for c in cands:
        try:
            v = json.loads(c)
            if isinstance(v, dict):
                return v, None
            errs.append("top-level JSON must be an object")
        except json.JSONDecodeError as e:
            errs.append(str(e))
    return None, " | ".join(errs)


# 讀模型設定；沒有指定就用設定檔的第一個模型
def load_model(name, base_url):
    cfg = json.loads(PILOT_CONFIG.read_text(encoding="utf-8"))
    models = cfg["models"]
    if name is None:
        entry = dict(models[0])
    else:
        entry = next((dict(m) for m in models if name in (m["name"], m["model"])), None)
        if entry is None:
            entry = {"name": name.replace(":", "_"), "model": name, "provider": "ollama",
                     "base_url": models[0]["base_url"]}
    # 只允許 Ollama，不會改用其他供應商
    if entry.get("provider", "ollama") != "ollama":
        raise SystemExit(f"只支援 provider ollama，{entry['name']} 是 {entry['provider']}")
    if base_url:
        entry["base_url"] = base_url
    return entry, cfg


# 負責呼叫 LLM 和管理快取。
class LLM:
    def __init__(self, entry, cfg, offline, cache_dir):
        self.entry, self.cfg, self.offline, self.cache = entry, cfg, offline, cache_dir
        self.base = entry["base_url"].rstrip("/")
        self.checked = False
        self.calls = Counter()

    # 組出要送給 Ollama 的內容
    def payload(self, system, user, schema):
        e, c = self.entry, self.cfg
        p = {"model": e["model"], "stream": False,
             "format": schema if c.get("structured_output", True) else "json",
             "keep_alive": e.get("keep_alive", c.get("keep_alive", "15m")),
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
             # 溫度 0＋固定種子：讓同一題盡量得到同一個答案
             "options": {"temperature": e.get("temperature", c.get("temperature", 0)),
                         "seed": e.get("seed", c.get("seed", 42)),
                         "num_ctx": e.get("num_ctx", c.get("num_ctx", 16384)),
                         "num_predict": e.get("num_predict", c.get("num_predict", 4096))}}
        if "think" in e:
            p["think"] = bool(e["think"])
        return p

    # 實際連線；連不到或出錯就清楚報錯並停止
    def _http(self, url, payload=None, timeout=30):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"},
                                     method="GET" if payload is None else "POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"Ollama 回傳 HTTP {exc.code}（{url}）：{exc.read().decode('utf-8', 'replace')}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise SystemExit(f"連不到 Ollama（{url}）：{exc}\n請在有 Ollama 的主機執行，或先 `ollama serve`；"
                             "本程式不會改用其他供應商。只想用快取重現請加 --offline。")

    # 第一次呼叫前，先確認 Ollama 有開、模型有下載
    def check(self):
        if self.checked:
            return
        tags = self._http(self.base + "/api/tags")
        names = {m.get("name") for m in tags.get("models", [])} | {m.get("model") for m in tags.get("models", [])}
        want = self.entry["model"]
        if want not in names and f"{want}:latest" not in names:
            raise SystemExit(f"Ollama 上沒有模型 {want}，請先 `ollama pull {want}`。現有：{sorted(n for n in names if n)}")
        self.checked = True

    # 問 LLM 一次：問過的直接用存好的回答，沒問過才真的呼叫。
    def call(self, meta, system, user, schema):
        payload = self.payload(system, user, schema)
        # 用 prompt＋模型設定算出指紋（key）；內容只要改一個字，指紋就不同
        key = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        unit = re.sub(r"[^A-Za-z0-9_.-]", "_", meta["unit"])
        name = f"{meta['case']}_{meta['task']}_{unit}_{'anon_' if meta['anonymized'] else ''}{key[:12]}.json"
        path = self.cache / name
        # 情況 1：快取裡有 → 直接用
        if path.exists():
            rec = json.loads(path.read_text(encoding="utf-8"))
            if rec.get("key") != key:
                raise SystemExit(f"快取檔 {name} 的 key 不符，請檢查")
            self.calls["cache"] += 1
            return rec, name, True
        # 情況 2：快取沒有，但指定了 --offline → 停止
        if self.offline:
            raise SystemExit(f"--offline：快取中沒有這次呼叫（{name}）。請先在有 Ollama 的主機跑一次不加 --offline。")
        # 情況 3：真的呼叫 LLM，並計時
        self.check()
        t0 = time.perf_counter()
        resp = self._http(self.base + "/api/chat", payload,
                          timeout=int(self.entry.get("timeout_seconds", self.cfg.get("timeout_seconds", 1200))))
        elapsed = time.perf_counter() - t0
        # 取出回答，解析成 JSON
        raw = resp.get("message", {}).get("content", "")
        parsed, err = extract_json_object(raw)
        # 存成快取：問題、回答、設定、花費時間都記下來
        rec = {"key": key, **meta, "model": self.entry["model"], "model_name": self.entry.get("name"),
               "base_url": self.base,
               "params": {k: payload[k] for k in ("options", "format", "keep_alive", "stream") if k in payload}
               | ({"think": payload["think"]} if "think" in payload else {}),
               "system_prompt": system, "user_prompt": user,
               "raw_response": raw, "thinking": resp.get("message", {}).get("thinking", ""),
               "parsed": parsed, "parse_error": err,
               "elapsed_seconds": round(elapsed, 3),
               "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "ollama_stats": {k: resp.get(k) for k in ("total_duration", "load_duration", "prompt_eval_count",
                                                          "eval_count", "eval_duration", "done_reason")}}
        self.cache.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        self.calls["new"] += 1
        return rec, name, False


# ======================================================================= 一個案例
# 安全檢查：確認 LLM 沒有動到不該動的條目，動到就停止。
def check_untouched(base, new):
    """LLM 不能改動非 LLM 已確定的條目：已命名條目完全相同；靜態條目只允許改成 LLM剔除。"""
    def strip(e):
        return {k: v for k, v in e.items() if k not in ("status", "llm_rationale", "llm_cache_file")}

    for a, act in base["actions"].items():
        for key in ("requires", "adds", "deletes"):
            b, n = act[key], new["actions"][a][key]
            same_named = [e for e in b if e["status"] == NAMED] == [e for e in n if e["status"] == NAMED]
            same_static = [strip(e) for e in b if e["status"] == STATIC] == \
                          [strip(e) for e in n if e["status"] in (STATIC, LLM_DROPPED)]
            if not (same_named and same_static):
                raise SystemExit(f"[check] {base['case']} {a} {key}：LLM 改動了非 LLM 已確定的條目")
    for s0, s1 in zip(base["states"], new["states"]):
        if s0["status"] == NAMED and s0 != s1:
            raise SystemExit(f"[check] {base['case']} {s0['id']}：LLM 改動了已命名狀態")
    if base["static_predicates"] != new["static_predicates"]:
        raise SystemExit(f"[check] {base['case']}：靜態 predicate 集合被改動")


# 把 prompt 存成文字檔，方便人工檢查
def write_prompt(folder, name, system, user, schema):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.txt").write_text(
        "=== system ===\n" + system + "\n\n=== user ===\n" + user + "\n\n=== format (JSON schema) ===\n"
        + json.dumps(schema, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# 【主函式】跑完一個案例。
def run_case(case, llm, anon, seed, export_only):
    # 重新建一次非 LLM 草稿，並確認和之前存檔的一樣
    full = OB.build_case_full(case)
    base = full["onto"]
    stored = RES / case / "ontology_base.json"
    if stored.exists() and json.loads(stored.read_text(encoding="utf-8")) != base:
        raise SystemExit(f"{case}：重新建構的 Ontology 和 results/{case}/ontology_base.json 不同（雜湊種子？）")
    # 準備詞彙和物件名稱（匿名版要全部換成代號）
    vocab = read_domain_vocab(DATA / case / "domain.pddl")
    objects = {o for p in full["problems"].values() for o in p["objects"]} | \
              {o for _, plan in full["plans"] for _, args in plan for o in args}
    N = Namer(vocab, objects, anon, seed)
    sfx = "_anon" if anon else ""
    pdir = RES / case / f"prompts{sfx}"
    log = {"case": case, "anonymized": anon, "anon_seed": seed if anon else None,
           "model": None if export_only else llm.entry["model"], "A": [], "B": []}

    used_urls = set()

    # 送出一題：先檢查有沒有洩漏原名 → 存下 prompt → 呼叫 LLM
    def send(task, unit, user, schema):
        leaked = N.leaks(SYSTEM + "\n" + user)
        if leaked:
            raise SystemExit(f"[anonymize] {case} {task} {unit} 的 prompt 出現原始名稱或領域字詞：{leaked}")
        write_prompt(pdir, f"{task}_{unit}", SYSTEM, user, schema)
        if export_only:
            return None, None, None
        rec, cf, cached = llm.call({"case": case, "task": task, "unit": unit, "anonymized": anon}, SYSTEM, user, schema)
        used_urls.add(rec["base_url"])
        return rec, cf, cached

    # ---- A
    # 子任務 A：只問「未命名」或「不確定」的狀態
    dec_A = {}
    for st, r in sorted(full["naming"].items()):
        if r["status"] not in (UNNAMED, UNCERTAIN):
            continue
        ctx = state_context(st, r, full)
        rec, cf, cached = send("A", ctx["id"], prompt_A(ctx, full, vocab, N), SCHEMA_A)
        if export_only:
            continue
        # 驗證答案；答案是「命名」而且通過驗證，才採用
        d, reasons, warn = validate_A(rec["parsed"], ctx, full["preds"], N)
        if rec["parse_error"]:
            reasons = ["無法解析 JSON"]
        adopted = bool(d and d["decision"] == "name")
        p = rec["parsed"] or {}
        dec_A[ctx["id"]] = {"adopted": adopted,
                            "decision": d["decision"] if d else "rejected",
                            "predicate": d.get("predicate") if d else None,
                            "arg_order": d.get("arg_order") if d else None,
                            "confidence": p.get("confidence"), "rationale": p.get("rationale"),
                            "reasons": reasons, "cache_file": cf}
        # 完整記錄這一題的輸入、回答和驗證結果
        log["A"].append({
            "unit": ctx["id"],
            "input_summary": {"status_before": ctx["status"], "method_before": ctx["method"],
                              "state_parameters": len(ctx["param_sorts"]), "arity_needed": ctx["arity"],
                              "candidate_predicates": ctx["candidates"], "tie": ctx["tie"],
                              "elim_candidates": ctx["elim"], "tracked_positions": sorted(ctx["tracked_positions"]),
                              "n_instances": len(ctx["instances"]), "n_occurrences": ctx["n_occ"]},
            "cache_file": cf, "from_cache": cached, "elapsed_seconds": rec["elapsed_seconds"],
            "raw_output": rec["raw_response"], "parsed": rec["parsed"],
            "parsed_predicate_original": N.back_pred((rec["parsed"] or {}).get("predicate") or ""),
            "validation": {"ok": not reasons, "reasons": reasons, "warnings": warn},
            "decision": dec_A[ctx["id"]]["decision"], "adopted": adopted})

    # ---- B
    # 子任務 B：只問有靜態前提的動作
    dec_B = {}
    for a, act in sorted(base["actions"].items()):
        if not any(e["status"] == STATIC for e in act["requires"]):
            continue
        user, statics = prompt_B(a, act, full, vocab, N)
        rec, cf, cached = send("B", a, user, SCHEMA_B)
        if export_only:
            continue
        # 驗證答案；LLM 沒提到的條目一律保留
        out, issues = validate_B(rec["parsed"], a, statics, N, act["parameters"])
        dec_B[a] = {i: {"verdict": out.get(i, ("keep", ""))[0], "rationale": out.get(i, ("keep", "未提及，一律 keep"))[1],
                        "mentioned": i in out, "cache_file": cf} for i in range(len(statics))}
        log["B"].append({
            "unit": a, "input_summary": {"n_static": len(statics), "n_executions": statics[0].get("executions")},
            "cache_file": cf, "from_cache": cached, "elapsed_seconds": rec["elapsed_seconds"],
            "raw_output": rec["raw_response"], "parsed": rec["parsed"],
            "validation": {"ok": not issues and not rec["parse_error"],
                           "issues": issues + (["無法解析 JSON"] if rec["parse_error"] else [])},
            "decisions": [{"literal": "(" + " ".join([statics[i]["predicate"]] + statics[i]["alternatives"][0]) + ")",
                           "verdict": v["verdict"], "mentioned": v["mentioned"], "rationale": v["rationale"],
                           "adopted_drop": v["verdict"] == "drop"} for i, v in dec_B[a].items()]})
    if export_only:
        return None
    # 匿名版：存下代號對照表
    if anon:
        (RES / case / "anon_mapping.json").write_text(json.dumps({"seed": seed, "code_to_original": N.mapping()},
                                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    # 記錄用了什麼模型，以及 LLM 看得到、看不到哪些資訊
    meta = {"model": llm.entry["model"], "model_name": llm.entry.get("name"),
            "base_url": sorted(used_urls),  # 快取紀錄中實際呼叫的位址（離線重跑時不變）
            "temperature": llm.cfg.get("temperature", 0), "seed": llm.cfg.get("seed", 42),
            "think": llm.entry.get("think"), "anonymized": anon, "anon_seed": seed if anon else None}
    seen = ("錯誤 Domain 的 :types/:predicates（名稱、參數、型別）與動作名稱、:parameters；"
            "4 條計畫動作序列（標成 plan 1～4，不標成功或失敗）；由 problem :init/:goal 推得的已知事實（每個狀態 3～5 個出現實例）；"
            "非 LLM Ontology 的 LOCM 狀態、sort、param_sorts、出現的（動作, 參數位置）start/end、投票表、平手、刪去法候選、"
            "同 sort 已命名狀態與被追蹤位置、元數相符的候選 predicate；子任務 B 另有該動作的執行實例、靜態前提與支持次數、"
            "LOCM 已命名的該動作條目" + ("；所有名稱換成無意義代號" if anon else ""))
    unseen = "錯誤 Domain 的 pre/effect、正確 Domain、*.trace.json、case_manifest、SBFL 排名或分數、哪個動作可能有錯、哪些計畫失敗"
    # 產生三個版本的草稿，都是從同一份非 LLM 草稿複製出來再改
    out = {}
    for variant, useA, useB in (("llmA", True, False), ("llmB", False, True), ("llmAB", True, True)):
        o = copy.deepcopy(base)
        notes = apply_A(o, dec_A) if useA else []
        if useB:
            apply_B(o, dec_B)
        # 再確認一次 LLM 沒有動到不該動的條目
        check_untouched(base, o)
        o["config"] = f"plan_4.4+{variant}"
        o["frozen"] = True
        o["inputs_used"] = base["inputs_used"] + [f"LLM 看到：{seen}", f"LLM 沒看到：{unseen}"]
        o["llm"] = meta
        if notes:
            o["llm_notes"] = notes
        (RES / case / f"ontology_{variant}{sfx}.json").write_text(json.dumps(o, ensure_ascii=False, indent=1),
                                                                  encoding="utf-8")
        out[variant] = o
    (RES / case / f"llm_log{sfx}.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    return log


# 讀取命令列選項，逐案執行。
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", help="pddl_llm_pilot/config/models.json 的 name 或 model tag；預設第一個")
    ap.add_argument("--base-url", help="覆寫 Ollama 位址（預設用 models.json 的 base_url）")
    ap.add_argument("--offline", action="store_true", help="只用快取；缺快取就停止")
    ap.add_argument("--anonymize", action="store_true", help="名稱換成無意義代號（污染對照）")
    ap.add_argument("--anon-seed", type=int, default=0)
    ap.add_argument("--export-prompts", action="store_true", help="只寫出 prompt 文字檔，不呼叫 LLM")
    ap.add_argument("--cases", nargs="*")
    args = ap.parse_args()
    entry, cfg = load_model(args.model, args.base_url)
    llm = None if args.export_prompts else LLM(entry, cfg, args.offline, CACHE)
    # 沒有指定 --cases 就跑全部 30 案
    cases = [c for c in case_ids() if not args.cases or c in args.cases]
    t0 = time.perf_counter()
    for case in cases:
        log = run_case(case, llm, args.anonymize, args.anon_seed, args.export_prompts)
        if log:
            # 每跑完一案，印出摘要：採用幾個命名、剔除幾條
            nA = Counter(x["decision"] for x in log["A"])
            nB = sum(d["adopted_drop"] for x in log["B"] for d in x["decisions"])
            print(f"{case}{' (anon)' if args.anonymize else ''}: A 採用 {nA['name']}、no_predicate {nA['no_predicate']}、"
                  f"驗證失敗 {nA['rejected']}｜B 剔除 {nB}", flush=True)
    if args.export_prompts:
        print(f"prompt 已寫到 results/Hxx/prompts{'_anon' if args.anonymize else ''}/")
    else:
        print(f"LLM 呼叫：新 {llm.calls['new']}、快取 {llm.calls['cache']}；耗時 {time.perf_counter() - t0:.1f} 秒")


if __name__ == "__main__":
    main()
