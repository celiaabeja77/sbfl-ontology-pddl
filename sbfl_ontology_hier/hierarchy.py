# 【這支程式在做什麼】改動一：替物件類別建上下層，再用它檢查錯誤 Domain。
#
# 【做法】照 Cimiano 等人（2005）用 FCA 學概念階層的方法：
#   1. 排表格：每一類東西，會出現在哪些詞的哪一格
#      例：卡車會出現在 at 的第 1 格、in 的第 2 格
#   2. 打勾一樣的就合成上一層
#      例：卡車和飛機都會出現在 at 的第 1 格、in 的第 2 格 → 合成一群（我們叫它「交通工具」）
#   3. 用題目檔找「是一種」
#      例：有些地方是機場、有些不是 → 機場是一種地方
#
# 【表格的資料從哪裡來】只用這些，不看錯誤 Domain 的前提和效果，也不看正確答案：
#   - 草稿裡已取好名字的狀態（LOCM 學的）
#   - 題目檔的一開始和目標
#   - 計畫：用來知道每個物件是第幾類
#
# 【檢查規則「階層」】
# 每個詞的每一格，只能放某一群東西。錯誤 Domain 的某一行放了不屬於這一群的東西 → 可疑。
#   例：in 的第 2 格只能放交通工具。寫成 (in ?obj ?loc)，第 2 格放了地方 → 可疑
#
# 【不確定就不判斷】
#   - 某一格完全沒有資料 → 不檢查
#   - 草稿裡有沒取到名字的狀態，它可能就是這個詞 → 它牽涉到的類別也算可以放
from collections import defaultdict
from itertools import combinations

NAMED = "已命名"


# 每個物件是第幾類。看它在計畫裡出現在哪個動作的第幾格，再查草稿。
# 回傳 {(計畫編號, 物件): 第幾類}。不同計畫的同名物件當成不同的東西。
def object_sorts(plans, draft):
    sort_of = {(a, int(i)): s for a, d in draft["action_param_sorts"].items() for i, s in d.items()}
    out = {}
    for tid in sorted(plans):
        for name, args in plans[tid]:
            for i, o in enumerate(args):
                if (name, i) in sort_of:
                    out.setdefault((tid, o), sort_of[(name, i)])
    return out


# ════════ 第 1 步：排表格 ════════
# 回傳：
#   attrs  ：每一類可以出現在哪些格。例：attrs[4] = {("at", 0), ("in", 1), ("truck", 0)}
#            格子從 0 開始數，("in", 1) 是 in 的第 2 格
#   subtype：「是一種」的關係。例：第 3 類裡只有一部分是 airport → 機場是一種地方
def build_table(draft, plans, problems):
    osort = object_sorts(plans, draft)
    # 每一類有哪些物件
    members = defaultdict(set)
    for k, s in osort.items():
        members[s].add(k)
    attrs = defaultdict(set)

    # 資料 1：草稿裡已取好名字的狀態
    # 例：包裹的狀態「in」記住一台卡車 → 包裹可以放 in 的第 1 格，卡車可以放 in 的第 2 格
    for st in draft["states"]:
        if st["status"] != NAMED:
            continue
        # 這個狀態牽涉到的類別：主角放第一個，後面是要記住的東西
        args = [st["sort"], *st["param_sorts"]]
        for perm in st["perms"]:
            # perm 說明每一格放的是誰
            for j, i in enumerate(perm):
                attrs[args[i]].add((st["name"], j))

    # 資料 2：題目檔的一開始和目標
    # 例：(in-city l00 c0)，l00 是第 3 類、c0 是第 5 類 → 第 3 類可以放 in-city 的第 1 格……
    cover = defaultdict(set)
    for tid in sorted(problems):
        for fact in sorted(problems[tid]["init"] | problems[tid]["goal"]):
            for j, o in enumerate(fact[1:]):
                s = osort.get((tid, o))
                # 沒在計畫裡出現過的物件，不知道是第幾類，跳過
                if s is None:
                    continue
                attrs[s].add((fact[0], j))
                cover[(s, fact[0])].add((tid, o))

    # 「是一種」：只有一格的固定詞（例如 airport），如果某一類只有一部分物件有它 → 那一部分是一種子類
    subtype = []
    for (s, p), objs in sorted(cover.items()):
        if p in draft["static_predicates"] and len(objs) < len(members[s]) and (p, 0) in attrs[s]:
            n_args = {len(f) - 1 for prob in problems.values() for f in prob["init"] if f[0] == p}
            if n_args == {1}:
                subtype.append({"sort": s, "predicate": p, "objects": len(objs), "of": len(members[s])})
    return {s: attrs[s] for s in sorted(attrs)}, subtype


# ════════ 第 2 步：打勾一樣的合成上一層 ════════
# 試遍所有「幾類放在一起」的組合，看它們共同的勾是什麼（intent），
# 再找出所有有這些勾的類別（extent）。每一組 (extent, intent) 就是一個節點。
# 例：{卡車, 飛機} 共同的勾是 {at 第1格, in 第2格}，有這些勾的只有卡車和飛機 → 一個節點
def build_concepts(attrs):
    sorts = sorted(attrs)
    # 類別最多十幾個，組合數還算少；太多就停下來，避免算太久
    if len(sorts) > 16:
        raise SystemExit("類別太多，組合數太大")
    nodes = {}
    for r in range(1, len(sorts) + 1):
        for group in combinations(sorts, r):
            intent = frozenset.intersection(*(frozenset(attrs[g]) for g in group))
            extent = frozenset(g for g in sorts if intent <= attrs[g])
            nodes[extent] = intent
    # 上下層：一個節點的上一層，是「包含它、而且最小」的節點
    parent = {}
    for e in nodes:
        bigger = [f for f in nodes if e < f]
        parent[e] = [f for f in bigger if not any(e < g < f for g in bigger)]
    return nodes, parent


# ════════ 第 3 步：每一格可以放哪一群 ════════
# allowed[(詞, 第幾格)] = 可以放的類別（某個節點的成員）
# maybe[(詞, 第幾格)]   = 草稿裡沒取到名字的狀態，可能也是這個詞 → 這些類別也不能說錯
def slot_rules(attrs, nodes, draft, preds):
    allowed = {}
    seen = defaultdict(set)
    for s, a in attrs.items():
        for slot in a:
            seen[slot].add(s)
    for slot, sorts in seen.items():
        # 找包含這些類別、而且最小的節點
        intent = frozenset.intersection(*(frozenset(attrs[g]) for g in sorts))
        allowed[slot] = sorted(g for g in attrs if intent <= attrs[g])
    maybe = defaultdict(set)
    for st in draft["states"]:
        if st["status"] == NAMED:
            continue
        args = [st["sort"], *st["param_sorts"]]
        # 有名字但順序不確定 → 只可能是這個詞；沒名字 → 格數相同的詞都有可能
        names = [st["name"]] if st.get("name") else [p for p, n in preds.items() if n == len(args)]
        for p in names:
            for j in range(len(args)):
                maybe[(p, j)] |= set(args)
    return allowed, maybe


# 建好整個階層。回傳一個 dict，存檔和檢查都用它。
def build(draft, plans, problems, preds):
    attrs, subtype = build_table(draft, plans, problems)
    nodes, parent = build_concepts(attrs)
    allowed, maybe = slot_rules(attrs, nodes, draft, preds)
    return {"attrs": attrs, "subtype": subtype, "nodes": nodes, "parent": parent,
            "allowed": allowed, "maybe": maybe}


# ════════ 檢查規則「階層」 ════════
# 回傳 {行的編號: 理由}
def violations(rows, draft, h, label):
    sort_of = {(a, int(i)): s for a, d in draft["action_param_sorts"].items() for i, s in d.items()}
    found = {}
    for r in rows:
        # 空位沒有內容，不用檢查
        if r["_part"] == "add_slot":
            continue
        a, (p, idx) = r["_action"], r["_lit"]
        # 一格一格看
        for j, i in enumerate(idx):
            s = sort_of.get((a, i))
            ok = h["allowed"].get((p, j))
            # 不知道是第幾類、或這一格沒有資料 → 不判斷
            if s is None or ok is None:
                continue
            # 不在可以放的那一群，也不在「可能」裡 → 可疑
            if s not in ok and s not in h["maybe"].get((p, j), ()):
                found[r["assertion_id"]] = (f"{p} 的第 {j + 1} 格只能放 {'、'.join(label.get(g, str(g)) for g in ok)}，"
                                            f"這裡放了 {label.get(s, str(s))}")
                break
    return found


# 把階層寫成給人看的文字（報告用）
def describe(h, label):
    nodes, parent = h["nodes"], h["parent"]
    name = lambda e: "、".join(label.get(g, str(g)) for g in sorted(e)) or "（空）"  # noqa: E731
    fmt = lambda i: "、".join(f"{p} 第{j + 1}格" for p, j in sorted(i)) or "（沒有共同的勾）"  # noqa: E731
    lines = []
    # 從最大的群往下印，越下面越細
    for e in sorted(nodes, key=lambda e: (-len(e), sorted(e))):
        if not e:
            continue
        up = "；上一層：" + "／".join(name(f) for f in parent[e]) if parent[e] else "（最上層）"
        lines.append(f"- {name(e)}　共同的勾：{fmt(nodes[e])}　{up}")
    for t in h["subtype"]:
        lines.append(f"- 「是一種」：{label.get(t['sort'], t['sort'])} 裡有 {t['objects']}/{t['of']} 個是 {t['predicate']}"
                     f" → {t['predicate']} 是一種 {label.get(t['sort'], t['sort'])}")
    return lines
