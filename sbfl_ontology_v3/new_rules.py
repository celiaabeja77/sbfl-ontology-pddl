# 【這支程式在做什麼】第 2 步：兩條新檢查＋修好規則 2。
#
# 這三個改動都只看結構，不看具體的詞，換到別的 domain 也能用。
#
# 新檢查 A「拿掉又加回」：
#   錯誤 Domain 的同一個動作，拿掉一條、又加上一模一樣的一條 → 加上的那一行可疑。
#   原因：兩條一起出現時，加上會蓋過拿掉，等於這件事沒有改變，正確的 Domain 不會這樣寫。
#   例（H40）：拿掉 (at ?obj ?loc)，又加上 (at ?obj ?loc)
#
# 新檢查 B「動到固定的事」：
#   草稿認為永遠不會變的詞（例如 airport），錯誤 Domain 卻在效果裡拿掉或加上它 → 那一行可疑。
#   例（H53）：卸貨後拿掉 (airport ?loc)
#   不確定就不判斷：草稿裡有沒取到名字的狀態，而且格數和這個詞一樣，
#   那個狀態可能就是這個詞（會變的），就不檢查這個詞。
#
# 修好規則 2：
#   原本：草稿要 (location ?x)，錯誤 Domain 沒有，但有一行 (airport ?x) 格子一樣 → (airport ?x) 加分
#   問題：草稿自己也要 (airport ?x)，代表這行是對的，卻被加分
#   修好：草稿自己也有的行，不會被當成「被換掉的」那一行
from collections import defaultdict

from rerank import BASE_STATUS, RULE5, constraints, fmt, persists  # 原本的程式，只借用

NAMED = "已命名"


# ════════ 修好規則 2 的規則 1～5 ════════
# 和原本 rerank.py 的 reason() 一樣，只有規則 2 多一個條件（標【修好】的那行）。
def reason_fixed(rows, onto, dom, with_delete_rule=True, statuses=BASE_STATUS):
    by_part = defaultdict(list)
    slot = {}
    for r in rows:
        if r["_part"] == "add_slot":
            slot[r["_action"]] = r["assertion_id"]
        else:
            by_part[(r["_action"], r["_part"])].append(r)
    cons = constraints(onto, statuses)
    # 草稿在每個動作、每個部位「自己也有」的條目
    agreed = defaultdict(set)
    for c in cons:
        agreed[(c["action"], c["part"])].add(c["lit"])
    plans = defaultdict(set)
    for c in cons:
        a, part, lit = c["action"], c["part"], c["lit"]
        cands = by_part.get((a, part), [])
        # 規則 1：錯誤 Domain 也有 → 不加分
        if any(r["_lit"] == lit for r in cands):
            continue
        # 規則 2：格子一樣、詞不一樣的行
        same_args = [r for r in cands if r["_lit"][1] == lit[1] and r["_lit"][0] != lit[0]
                     and r["_lit"] not in agreed[(a, part)]]  # 【修好】草稿自己也有的行不算
        if len(same_args) == 1:
            plans[same_args[0]["assertion_id"]] |= c["plans"]
        # 規則 4：好幾行都可能 → 不加分
        elif len(same_args) > 1:
            continue
        # 規則 3：少了一條新增效果 → 空位加分
        elif part == "add" and a in slot:
            plans[slot[a]] |= c["plans"]
    # 規則 5：草稿說動作後還成立，錯誤 Domain 卻拿掉 → 那一行加分
    if with_delete_rule:
        for a in {r["_action"] for r in rows}:
            for lit, ps, _, _ in persists(onto, a, statuses):
                for r in by_part.get((a, "del"), []):
                    if r["_lit"] == lit:
                        plans[r["assertion_id"]] |= ps
    return {k: sorted(v) for k, v in plans.items()}


# ════════ 新檢查 A「拿掉又加回」 ════════
def delete_then_add(rows):
    found = {}
    by_action = defaultdict(lambda: {"add": [], "del": []})
    for r in rows:
        if r["_part"] in ("add", "del"):
            by_action[r["_action"]][r["_part"]].append(r)
    for a, part in by_action.items():
        dels = {r["_lit"] for r in part["del"]}
        for r in part["add"]:
            if r["_lit"] in dels:
                found[r["assertion_id"]] = f"{a} 拿掉 {r['literal']} 又加回同一條，等於沒有改變"
    return found


# ════════ 新檢查 B「動到固定的事」 ════════
def touches_static(rows, draft, preds):
    # 沒取到名字的狀態，可能是哪些格數的詞 → 這些格數的詞都不確定是不是固定的
    unsure = {1 + len(s["param_sorts"]) for s in draft["states"] if s["status"] != NAMED}
    static = {p for p in draft["static_predicates"] if preds.get(p) not in unsure}
    found = {}
    for r in rows:
        if r["_part"] in ("add", "del") and r["_lit"][0] in static:
            found[r["assertion_id"]] = f"{r['_lit'][0]} 是固定不變的，效果卻{'拿掉' if r['_part'] == 'del' else '加上'}它"
    return found
