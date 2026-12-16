# 【這支程式在做什麼】
# 用 LOCM 的兩個假設檢查錯誤 Domain，找出可疑的行。
# 這裡只有檢查規則，不包含 LOCM 本身。LOCM 在原本的資料夾，這裡只讀它的結果：
#   sbfl_ontology_llm/locm_patched.py   執行 LOCM，學出類別和狀態
#   sbfl_ontology_llm/ontology_build.py 幫狀態取名字，做成草稿
#
# 【兩條規則】
# LOCM（Cresswell 等人）本來就有兩個假設，這裡把它們變成檢查規則：
#   假設 1：每個物件屬於一個類別，同一個動作參數永遠是同一類
#      → 規則「類別」：某一類的東西，只能出現在 LOCM 學過的狀態裡
#        例（H28）：(in ?truck ?obj) 是「卡車在包裹裡」，LOCM 沒看過 → 可疑
#   假設 2：每個物件同一時間只在一個狀態，動作讓它從一個狀態換到另一個
#      → 規則「唯一狀態」：一個動作讓它離開幾個狀態，就要進入幾個狀態；前提也不能要求它同時在兩個狀態
#        例（H51）：卸貨時多寫 (not (at ?truck ?loc))，卡車離開原地卻沒有新地點 → 可疑
#
# 【用到的資料】
#   draft  ：原本草稿裡 LOCM 學到的類別、狀態，和對應好的狀態名字（at、in）
#   rows   ：錯誤 Domain 的每一行（要檢查的對象）
#   params ：每個動作有哪些參數
#   不讀正確答案。
#
# 【不確定就不判斷】
#   一個類別的狀態要全部都有名字，才檢查這一類的東西。
#
# 【兩個函式】
#   learn()      整理 LOCM 學到的東西，做成「每一類可以有哪些狀態」的表
#   violations() 拿這張表檢查錯誤 Domain 的每一行
from collections import defaultdict


# ════════ 第一部分：整理 LOCM 學到的東西 ════════
# 回傳三個表：
#   sort_of：每個動作的每個參數是哪一類
#   known  ：每一類可以有哪些狀態
#   label  ：每一類的名稱，只用來寫理由給人看
def learn(draft):
    # ── 表 1：sort_of ──
    # LOCM 不知道「卡車」「包裹」這些詞，只用編號表示類別。
    # Logistics：第 1 類＝包裹、第 2 類＝飛機、第 3 類＝地點、第 4 類＝卡車、第 5 類＝城市
    # 參數從 0 開始數，load-truck 的參數是 (?obj ?truck ?loc)，所以：
    #   ("load-truck", 0) → 1   ?obj 是包裹
    #   ("load-truck", 1) → 4   ?truck 是卡車
    #   ("load-truck", 2) → 3   ?loc 是地點
    sort_of = {(a, int(i)): s for a, d in draft["action_param_sorts"].items() for i, s in d.items()}

    # 把 LOCM 學到的狀態依類別分組，例如第 1 類（包裹）有 at 地點、in 飛機、in 卡車
    by_sort = defaultdict(list)
    for s in draft["states"]:
        by_sort[s["sort"]].append(s)

    # ── 表 2：known ──
    # 一個狀態寫成三個東西：(predicate, 各參數的類別, 這個東西在第幾個參數)
    # 例：卡車的狀態「at 地點」→ ("at", (4, 3), 0)
    #     at 的第 0 個參數是第 4 類（卡車），第 1 個參數是第 3 類（地點），
    #     最後的 0 表示這個狀態的主角（卡車）在第 0 個參數
    # 整張表的例子：
    #   第 1 類（包裹）：("at", (1, 3), 0)、("in", (1, 2), 0)、("in", (1, 4), 0)
    #   第 2 類（飛機）：("at", (2, 3), 0)
    #   第 4 類（卡車）：("at", (4, 3), 0)
    known = {}
    for sort, states in by_sort.items():
        # 有任何一個狀態沒名字，這一類就不檢查。
        # 原因：例如包裹的「in 飛機」沒名字，表裡就少這一項，
        #       正確的 (in ?obj ?airplane) 會被當成沒看過，變成冤枉對的行。
        if any(s["status"] != "已命名" for s in states):
            continue
        known[sort] = set()
        for s in states:
            # args：這個狀態牽涉到的類別，主角放第一個，後面是其他參數
            # 例：卡車 at 地點 → [4, 3]
            args = [sort, *s["param_sorts"]]
            # perm：這些東西在 predicate 裡的順序
            # 例：[0, 1] 表示照原順序 → at(卡車, 地點)；[1, 0] 表示對調 → at(地點, 卡車)
            # perm.index(0)：主角排在第幾個參數
            # 一個狀態可能有好幾種順序，全部記下來
            for perm in s["perms"]:
                known[sort].add((s["name"], tuple(args[i] for i in perm), perm.index(0)))

    # ── 表 3：label ──
    # 收集每一類在動作裡用過的參數名稱，例如第 3 類用過 ?loc、?loc-from、?loc-to
    names = defaultdict(set)
    for a, act in draft["actions"].items():
        for i, p in enumerate(act["parameters"]):
            if (a, i) in sort_of:
                names[sort_of[(a, i)]].add(p)
    # 組成給人看的名稱，例如 第4類(?truck)
    label = {s: f"第{s}類({'/'.join(sorted(n))})" for s, n in names.items()}
    return sort_of, known, label


# ════════ 第二部分：檢查錯誤 Domain ════════
# 回傳可疑的行和理由：{行的編號: {規則名稱: 理由}}
# 例（H51）：{"UNLOAD-TRUCK.effect[3]": {"唯一狀態": "執行 unload-truck 之後，?truck 離開 1 個狀態，只進入 0 個"}}
#
# rows 裡每一行會用到的欄位：
#   assertion_id：行的編號，例如 UNLOAD-TRUCK.effect[3]
#   _action     ：屬於哪個動作，例如 unload-truck
#   _part       ：哪一種行。pre＝前提、add＝新增效果、del＝刪除效果、
#                 add_slot＝空位（代表這個動作可能漏寫一條新增效果）
#   _lit        ：內容，寫成 (predicate, 用到動作的第幾個參數)
#                 例：unload-truck 的參數是 (?obj ?truck ?loc)，(at ?truck ?loc) → ("at", (1, 2))
def violations(rows, draft, params):
    sort_of, known, label = learn(draft)
    # 可疑的行都記在這裡
    found = defaultdict(dict)

    # 每個 predicate 的主角在第幾個參數。
    # 例：at(卡車, 地點) 的主角是卡車 → tracked["at"] = {0}
    #     in(包裹, 卡車) 的主角是包裹 → tracked["in"] = {0}
    tracked = defaultdict(set)
    for states in known.values():
        for p, _, pos in states:
            tracked[p].add(pos)

    # ──────── 規則「類別」：這一行的狀態，LOCM 看過嗎？ ────────
    # holder 記錄每一行的主角是動作的第幾個參數，下面的規則「唯一狀態」會用到。
    # 例：unload-truck 的 (at ?truck ?loc)，主角是 ?truck → holder = {1}
    holder = defaultdict(set)
    # 一行一行檢查
    for r in rows:
        # 空位沒有內容，不用檢查
        if r["_part"] == "add_slot":
            continue
        # 例（H28）：(in ?truck ?obj) → a = "unload-truck"、p = "in"、idx = (1, 0)
        a, (p, idx) = r["_action"], r["_lit"]
        # 把參數換成類別：?truck 是第 4 類、?obj 是第 1 類 → sorts = (4, 1)
        sorts = tuple(sort_of.get((a, i)) for i in idx)
        # 有參數不知道是哪一類 → 不判斷
        if None in sorts:
            continue
        # checked：這一行有沒有真的檢查到。沒檢查到就不能說它錯。
        checked = False
        for pos in sorted(tracked.get(p, ())):
            # 主角這一類在表裡（狀態都有名字）才檢查
            if pos < len(idx) and sorts[pos] in known:
                checked = True
                # 在表裡找到 → LOCM 看過，這一行沒問題，記下主角是誰
                # 例：at(卡車, 地點) → ("at", (4, 3), 0) 在表裡 → 沒問題
                if (p, sorts, pos) in known[sorts[pos]]:
                    holder[r["assertion_id"]].add(idx[pos])
        # 檢查過，但表裡都沒有 → 可疑
        # 例（H28）：in(卡車, 包裹) → ("in", (4, 1), 0) 不在卡車的表裡 → 可疑
        if checked and not holder[r["assertion_id"]]:
            found[r["assertion_id"]]["類別"] = f"LOCM 沒看過 {p}({', '.join(label[s] for s in sorts)}) 這種狀態"

    # ──────── 規則「唯一狀態」：離開和進入的狀態一樣多嗎？ ────────
    # 一個動作一個動作檢查。names 是動作的參數，例如 unload-truck → [?obj, ?truck, ?loc]
    for a, names in params.items():
        # 這個動作的所有行
        mine = [r for r in rows if r["_action"] == a]
        # 這個動作的空位編號，例如 UNLOAD-TRUCK.add_effect_slot
        slot = next((r["assertion_id"] for r in mine if r["_part"] == "add_slot"), None)
        # 一個參數一個參數檢查，例如先看 ?obj，再看 ?truck，再看 ?loc
        for i, name in enumerate(names):
            # 這一類的狀態沒有全部命名 → 不檢查
            if sort_of.get((a, i)) not in known:
                continue
            # 找出主角是這個參數的行，依前提、新增、刪除分開放。
            # 例（H51）unload-truck 的 ?truck：
            #   pre：(at ?truck ?loc)         ← 原本在這裡
            #   del：(not (at ?truck ?loc))   ← 離開（這行是錯誤）
            #   add：沒有                      ← 沒有進入任何地方
            part = defaultdict(list)
            for r in mine:
                if i in holder.get(r["assertion_id"], ()):
                    part[r["_part"]].append(r["assertion_id"])

            # 情況一：離開的比進入的多 → 做完動作後，它沒有狀態了
            # 可能是多寫一行刪除，也可能是漏寫一行新增，這裡分不出來，
            # 所以刪除的行和空位都標為可疑。
            # 例（H51）：?truck 離開 1 個、進入 0 個 → 標 effect[3] 和空位
            if len(part["del"]) > len(part["add"]):
                for k in part["del"] + ([slot] if slot else []):
                    found[k]["唯一狀態"] = f"執行 {a} 之後，{name} 離開 {len(part['del'])} 個狀態，只進入 {len(part['add'])} 個"
            # 情況二：進入的比離開的多 → 做完動作後，它同時在兩個狀態
            # 例：卡車開到新地點，卻沒有離開舊地點
            # 新增的行都標為可疑。
            elif len(part["add"]) > len(part["del"]):
                for k in part["add"]:
                    found[k]["唯一狀態"] = f"執行 {a} 之後，{name} 進入 {len(part['add'])} 個狀態，只離開 {len(part['del'])} 個"
            # 情況三：前提要求它同時在兩個狀態 → 不可能發生
            # 例：前提同時要求包裹在地點、又在卡車裡
            # 這些前提都標為可疑。
            if len(part["pre"]) > 1:
                for k in part["pre"]:
                    found[k]["唯一狀態"] = f"{a} 要求 {name} 同時在 {len(part['pre'])} 個狀態"
    return found
