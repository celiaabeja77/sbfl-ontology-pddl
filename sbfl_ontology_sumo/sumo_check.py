# 【這支程式在做什麼】用 SUMO 的規則檢查錯誤 Domain 的每一行。
#
# 【參考文獻】規則都來自 SUMO（Merge.kif），我們只是把它寫成對 PDDL 的檢查：
#   移動 Translocation／Vehicle：被移動的東西，開始時在起點（origin），結束時在終點（destination）
#       (=> (objectTransferred ?P ?OBJ) ... (located ?OBJ ?O) 在之前，(located ?OBJ ?D) 在之後)
#   放到 Putting：東西放到 destination，結束時 located 在那裡
#   拿走 Removing：東西從 origin 拿走，開始時 located 在那裡，結束時不在
#   located 的第 2 格是地方；交通工具裡面的東西，用 contains（我們的小表：in）
#
# 【自己的設計】怎麼把 SUMO 的規則套到 PDDL：
#   1. 誰是起點、誰是終點：看草稿（LOCM）裡，同一個東西動作前記住哪個參數、動作後記住哪個參數
#      例：drive-truck 前卡車記住 ?loc-from，後記住 ?loc-to → 起點 ?loc-from，終點 ?loc-to
#   2. 放到／拿走的東西：參數裡唯一一個不是交通工具、也不是地方的
#      地點（終點或起點）：有交通工具就用交通工具，沒有就用唯一的地方
#   3. 找到 SUMO 說「應該有」的那一行，錯誤 Domain 卻沒有：
#      同一段裡，同一個東西、用 at／in 寫成別的 → 那一行可疑；都沒有又是新增效果 → 這個動作的空位可疑
#      SUMO 說應該有，錯誤 Domain 卻寫成相反（應該新增卻刪掉）→ 那一行可疑
#   4. 種類：at 的第 2 格放了交通工具或其他東西、in 的第 2 格放了地方 → 那一行可疑
#   不確定（查不到類別、找不到唯一的參數）就不檢查。
import re


def parse(lit):
    """「(not (at ?x ?y))」→ (是否否定, "at", ("?x", "?y"))"""
    neg = lit.strip().startswith("(not")
    toks = re.findall(r"[^\s()]+", lit.lower())
    if neg:
        toks = toks[1:]
    return neg, toks[0], tuple(toks[1:])


# 每一行屬於哪一段：pre（前提）、neg_pre（否定前提，不檢查）、add、del、slot（新增效果的空位）
def section(row):
    aid = row["assertion_id"]
    if aid.endswith("add_effect_slot"):
        return "slot"
    neg, _, _ = parse(row["literal"])
    if ".precondition" in aid:
        return "neg_pre" if neg else "pre"
    return "del" if neg else "add"


# 【改過一次，2026-12-17】同一種關係有好幾個 predicate 時，看參數挑一個（看到 LLM 回答後才改，報告要標明）
#   原因：LLM 可能把兩個 predicate 都說成「在某處」，例如 Logistics 的 at 和 in-city。
#   原本程式只記得其中一個，若記成 in-city，就會去找「卡車 in-city 起點」這種不存在的行，把對的行標成可疑。
#   做法（【自己的設計】）：要寫 (P x y) 時，從候選的 predicate 裡挑：
#     1. 只有一個候選 → 直接用（A、A2 都只有 at 一個，所以 A、A2 的結果不變）
#     2. Domain 有寫型別：留下 predicate 兩格的型別和 x、y 的型別一樣的
#        例：rovers 的 navigate(?x - rover ...)，at(rover, waypoint) 符合，at_lander(lander, waypoint) 不符合
#     3. 還是不只一個：看草稿（LOCM），留下「x 那一類東西的已命名狀態用 P，另一格是 y 那一類」的
#        例：Logistics 草稿裡卡車的狀態叫 at（卡車 at 地點），沒有叫 in-city 的狀態
#     4. 最後剩剛好一個才用；零個或好幾個 → 不確定，這一行不檢查
def pick(rel, x, y, a, params, relations, vocab, draft):
    cands = [p for p, r in relations.items() if r == rel]
    if len(cands) <= 1:
        return cands[0] if cands else None
    atype = dict((n.lower(), t) for n, t in next((v for k, v in vocab["actions"].items() if k.lower() == a), []))
    ptype = {k.lower(): [t for _, t in v] for k, v in vocab["predicates"].items()}
    tx, ty = atype.get(x), atype.get(y)
    if tx and ty:
        cands = [p for p in cands if ptype.get(p) == [tx, ty]]
    if len(cands) > 1:
        sorts = {int(k): v for k, v in (draft.get("action_param_sorts", {}).get(a) or {}).items()}
        sx, sy = sorts.get(params.index(x)), sorts.get(params.index(y))
        named = {st["name"] for st in draft.get("states", [])
                 if st.get("status") == "已命名" and st.get("sort") == sx and st.get("param_sorts") == [sy]
                 and [0, 1] in (st.get("perms") or [])}
        cands = [p for p in cands if p in named]
    return cands[0] if len(cands) == 1 else None


def expectations(a, info, params, draft, relations, vocab):
    """依 SUMO，這個動作「應該有」哪些行。回傳 [(段落, (predicate, 參數), 理由), ...]
    段落：pre＝前提、add＝新增效果、del＝刪除效果。查不到、不確定就回傳空的。"""
    has = set(relations.values())
    cat = {p: v["category"] for p, v in info["params"].items()}
    kind = info["kind"]
    out = []
    # ── 移動：從草稿找「動作前記住 o、動作後記住 d」的東西 ──
    if kind == "MOVE" and "located" in has:
        d = draft["actions"].get(a)
        if not d:
            return out
        before, after = {}, {}
        for part, store in (("requires", before), ("adds", after)):
            for e in d[part]:
                t = e.get("tracked_idx")
                if e.get("source") != "LOCM" or t is None:
                    continue
                for alt in e["alternatives_idx"]:
                    others = [i for i in alt if i != t]
                    if len(others) == 1 and others[0] is not None:
                        store.setdefault(t, set()).add(others[0])
        movers = []
        for t in before.keys() & after.keys():
            if len(before[t]) == 1 and len(after[t]) == 1:
                o, dd = next(iter(before[t])), next(iter(after[t]))
                names = [params[i] for i in (t, o, dd)]
                if o != dd and cat.get(names[0]) != "PLACE" and "VEHICLE" not in (cat.get(names[1]), cat.get(names[2])):
                    movers.append(names)
        if len(movers) > 1:
            movers = [m for m in movers if cat.get(m[0]) == "VEHICLE"]
        if len(movers) == 1:
            m, o, dd = movers[0]
            why = f"SUMO 移動：{m} 開始時在起點 {o}，結束時在終點 {dd}"
            for sec, place in (("pre", o), ("add", dd)):
                at = pick("located", m, place, a, params, relations, vocab, draft)
                if at:
                    out.append((sec, (at, (m, place)), why))
    # ── 放到／拿走：東西＝唯一不是交通工具也不是地方的參數；地點＝交通工具優先，否則唯一的地方 ──
    if kind in ("PUT", "REMOVE"):
        veh = [p for p in params if cat.get(p) == "VEHICLE"]
        pla = [p for p in params if cat.get(p) == "PLACE"]
        place = veh[0] if len(veh) == 1 else (pla[0] if not veh and len(pla) == 1 else None)
        rest = [p for p in params if cat.get(p) not in ("VEHICLE", "PLACE")]
        rel = "inside" if place in veh else "located"
        pred = pick(rel, rest[0], place, a, params, relations, vocab, draft) if place and len(rest) == 1 else None
        if pred:
            lit = (pred, (rest[0], place))
            if kind == "PUT":
                out.append(("add", lit, f"SUMO 放到：{rest[0]} 放到 {place} 之後，應該在那裡"))
            else:
                why = f"SUMO 拿走：{rest[0]} 從 {place} 拿走，開始時在那裡，結束時不在"
                out += [("pre", lit, why), ("del", lit, why)]
    return out


# 回傳 {行的編號: ("種類" 或 "動作", 理由)}
def violations(rows, mapping, vocab, draft):
    found = {}
    rel = mapping["relations"]
    by_action = {}
    for r in rows:
        a = r["assertion_id"].split(".")[0].lower()
        by_action.setdefault(a, []).append(r)
    for a, rs in by_action.items():
        info = mapping["actions"].get(a)
        params = [p.lower() for p, _ in next((v for k, v in vocab["actions"].items() if k.lower() == a), [])]
        if not info:
            continue
        cat = {p: v["category"] for p, v in info["params"].items()}
        lines = {}
        for r in rs:
            s = section(r)
            if s in ("pre", "add", "del"):
                _, p, args = parse(r["literal"])
                lines.setdefault(s, []).append((r["assertion_id"], (p, args)))
        # ── 種類 ──
        for s, items in lines.items():
            for aid, (p, args) in items:
                if len(args) != 2 or p not in rel:
                    continue
                c = cat.get(args[1])
                if rel[p] == "located" and c in ("VEHICLE", "OTHER"):
                    found.setdefault(aid, ("種類", f"SUMO：located 的第 2 格要是地方，{args[1]} 不是"))
                if rel[p] == "inside" and c == "PLACE":
                    found.setdefault(aid, ("種類", f"SUMO：地方不會裝著東西，{args[1]} 是地方"))
        # ── 移動、放到、拿走 ──
        slot = next((r["assertion_id"] for r in rs if section(r) == "slot"), None)
        opposite = {"add": "del", "del": "add"}
        for s, lit, why in expectations(a, info, params, draft, rel, vocab):
            have = lines.get(s, [])
            if any(l == lit for _, l in have):
                continue
            same = [aid for aid, (p, args) in have if p == lit[0] and args and args[0] == lit[1][0]]
            if not same:
                same = [aid for aid, (p, args) in have if p in rel and args and args[0] == lit[1][0]]
            if len(same) == 1:
                found.setdefault(same[0], ("動作", why + "，這行寫成別的"))
            elif not same and s == "add" and slot:
                found.setdefault(slot, ("動作", why + "，但沒有寫"))
            for aid, l in lines.get(opposite.get(s, ""), []):
                if l == lit:
                    found.setdefault(aid, ("動作", why + "，這行卻寫成相反"))
    return found
