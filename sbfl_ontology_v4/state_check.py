# 【這支程式在做什麼】新檢查「狀態」：種類一樣的格子，看每一格在動作前後的狀態。
#
# 為什麼要這條：
#   型別檢查（類別、階層）只看「這一格放的東西是哪一類」。
#   兩格放的東西不同類（包裹、卡車），對調了型別檢查就抓得到。
#   兩格放的東西同一類（兩塊積木、出發地和目的地），對調或寫錯了，型別檢查看不出來。
#
# 怎麼檢查：
#   草稿（LOCM 學的）記了每個動作裡，每個東西在動作前、動作後的狀態，連同它在哪一格。
#   例：drive-truck 開完車之後，卡車的狀態是 (at ?truck ?loc-to)
#   錯誤 Domain 的一行如果
#     1. 詞一樣（at），
#     2. 草稿追蹤的那個東西也在這一行裡（?truck），
#     3. 每一格的種類都一樣（卡車、地方），
#     4. 但是格子放的東西不一樣（?loc-from ≠ ?loc-to），
#   這一行就可疑。種類不一樣的情形留給型別檢查，這裡不重複標。
#
# 限制：草稿要有取到名字的狀態才能比。Blocksworld 的 on 沒取到名字，就檢查不到。
from collections import defaultdict

NAMED = "已命名"
PART = {"pre": ("requires", "動作前"), "add": ("adds", "動作後"), "del": ("deletes", "動作前（動作後離開）")}


def violations(rows, draft):
    sort_of = {(a, int(i)): s for a, d in draft["action_param_sorts"].items() for i, s in d.items()}
    sorts = lambda a, idx: tuple(sort_of.get((a, i)) for i in idx)  # noqa: E731
    # 草稿：(動作, 部位, 詞) → [(追蹤的東西, 可能的格子排法)]
    want = defaultdict(list)
    for a, act in draft["actions"].items():
        for part, (key, _) in PART.items():
            for e in act[key]:
                if e["status"] == NAMED and e.get("tracked_idx") is not None:
                    want[(a, part, e["predicate"])].append((e["tracked_idx"], [tuple(x) for x in e["alternatives_idx"]]))
    found = {}
    for r in rows:
        if r["_part"] not in PART:
            continue
        a, (p, idx) = r["_action"], r["_lit"]
        entries = want.get((a, r["_part"], p), [])
        # 草稿自己就有這樣寫 → 沒問題
        if any(idx in alts for _, alts in entries):
            continue
        if None in sorts(a, idx):
            continue
        for t, alts in entries:
            # 追蹤的東西要在這一行裡，種類要一樣，格子放的東西不一樣
            same = [x for x in alts if t in idx and sorts(a, x) == sorts(a, idx)]
            if same:
                names = draft["actions"][a]["parameters"]
                show = lambda x: f"({p} {' '.join(names[i] for i in x)})"  # noqa: E731
                found[r["assertion_id"]] = (f"{PART[r['_part']][1]}，{names[t]} 的狀態是 {show(same[0])}，"
                                            f"這裡寫成 {show(idx)}：種類一樣，但放的東西不同")
                break
    return found
