# 【這支程式在做什麼】v6 唯一的改動：沒取到名字的詞，從「固定不變」改成「不知道」。
#
# 原本：草稿把「沒被拿去命名、目標裡也沒有」的詞，全部當成固定不變。
# 問題：LOCM 有很多狀態沒取到名字，那些狀態可能就是這些詞。
#       例如 barman 的 clean（乾淨）其實會變，草稿卻以為不會變，
#       所以正確的「用過就不乾淨」被規則 5 標成錯的。
# 改法：一個詞如果「可能就是某個沒取到名字的狀態」，就算不知道，不拿它來說別的行有錯。
#
# 怎樣算「可能」（兩個都要符合）：
#   1. 格數一樣（v3 的「動到固定的事」已經這樣做）
#   2. 每一格放的種類也對得上（看題目檔一開始和目標；完全沒資料的就當作可能）
# 另外，後面不帶東西的詞（例如 handempty）LOCM 學不到，也算不知道（v5 已經這樣做）。
#
# 【參考文獻】一個東西的狀態、狀態沒有名字：LOCM（Cresswell、McCluskey、West，2013）
# 【參考文獻】固定前提的想法（每次執行都成立才當前提）：SAM（Stern、Juba，2017），原本的草稿就在用
# 【自己的設計】用格數和種類判斷一個詞是不是「不知道」，以及不知道就不拿來判斷
from collections import defaultdict
from itertools import permutations

import hierarchy  # 階層版的程式，只借用它的表格（每一類東西出現在哪個詞的哪一格）
from rerank import BASE_STATUS, constraints, persists

NAMED = "已命名"


# 回傳「不知道」的詞
def find(draft, plans, problems, preds):
    attrs, _ = hierarchy.build_table(draft, plans, problems)
    has_data = {slot for a in attrs.values() for slot in a}
    states = [[s["sort"], *s["param_sorts"]] for s in draft["states"] if s["status"] != NAMED]

    # 這個狀態有沒有可能就是這個詞：試每一種擺放順序
    def possible(p, sorts):
        return any(all((p, j) not in has_data or (p, j) in attrs.get(s, ()) for j, s in enumerate(order))
                   for order in permutations(sorts))
    unknown = set()
    for p in draft["static_predicates"]:
        n = preds.get(p)
        if n == 0 or any(len(sorts) == n and possible(p, sorts) for sorts in states):
            unknown.add(p)
    return unknown


# 規則 1～5（照 v3 修好規則 2 的版本），多了「不知道」的詞不拿來判斷。
#   skip_rule5：規則 5 不用不知道的詞（不說「這件事應該還成立」）
#   skip_pre  ：規則 2 也不用不知道的詞（不說「這裡應該要有這個前提」）
# 草稿和 Domain 都有的行，還是算兩邊同意，不會因此多標一行。
def reason(rows, onto, dom, unknown, skip_rule5, skip_pre):
    by_part, slot = defaultdict(list), {}
    for r in rows:
        if r["_part"] == "add_slot":
            slot[r["_action"]] = r["assertion_id"]
        else:
            by_part[(r["_action"], r["_part"])].append(r)
    cons = constraints(onto, BASE_STATUS)
    agreed = defaultdict(set)
    for c in cons:
        agreed[(c["action"], c["part"])].add(c["lit"])
    plans = defaultdict(set)
    for c in cons:
        a, part, lit = c["action"], c["part"], c["lit"]
        if skip_pre and lit[0] in unknown:   # 【v6】不知道的詞，不拿來說別的行有錯
            continue
        cands = by_part.get((a, part), [])
        if any(r["_lit"] == lit for r in cands):                     # 規則 1
            continue
        same = [r for r in cands if r["_lit"][1] == lit[1] and r["_lit"][0] != lit[0]
                and r["_lit"] not in agreed[(a, part)]]
        if len(same) == 1:                                           # 規則 2
            plans[same[0]["assertion_id"]] |= c["plans"]
        elif len(same) > 1:                                          # 規則 4
            continue
        elif part == "add" and a in slot:                            # 規則 3
            plans[slot[a]] |= c["plans"]
    for a in {r["_action"] for r in rows}:                           # 規則 5
        for lit, ps, _, _ in persists(onto, a, BASE_STATUS):
            if skip_rule5 and lit[0] in unknown:   # 【v6】不知道會不會變，就不能說它應該還在
                continue
            for r in by_part.get((a, "del"), []):
                if r["_lit"] == lit:
                    plans[r["assertion_id"]] |= ps
    return {k: len(v) for k, v in plans.items()}
