"""以 macq 0.4.1 的 LOCM 為核心，修補其第 7 步（動作 schema 形成）。

使用 macq 原本的：_get_sorts（物件分類）、_step1（狀態機）、_step3（參數假設）、
_step4（假設綁定）、_step5（移除不一致參數）。這幾步原封不動。

第 7 步改寫的原因（macq/extract/locm.py, v0.4.1）：
  (1) 第 916 行  `if end_state != start_state:`
      只有「起訖狀態不同」才寫出 add/del。像 drive-truck 的卡車、fly-airplane 的飛機，
      狀態機裡起訖都是同一個狀態，只有狀態參數（所在地點）換了，原程式就不寫 effect。
      修正為：起訖狀態不同 **或** 起訖狀態的參數綁定（對應到動作的哪個參數）不同時，
      都寫出 del(起始狀態) / add(結束狀態)。
  (2) 第 878–885 行以 state 名稱為 key 快取 _StateFluent 物件（fluents[action][name]）。
      同一動作的兩個參數位置若落在同一狀態（drive-truck 的 ?loc-from 與 ?loc-to），
      會共用同一個物件並重複 append 參數，產生 (sort4_state1 1 3 2 0 3 1 0) 這類錯誤元數。
      修正為每個 (動作, 參數位置, 起/訖) 各自建立一個字面。
  (3) 物件分類 _get_sorts（第 446–455 行）：合併兩個 sort 並 pop 掉 ap_sort 後，
      更新指標時用 `elif sort > min_idx: -= 1`，當 ap_sort > obj_sort 時，介於兩者之間的 sort
      編號也被錯誤減一，連鎖造成不同種類物件被併成同一 sort（H33 全部物件併成 1 個 sort）。
      這裡改用 LOCM 原定義的 union-find：每個 (動作, 參數位置) 一個類別，
      同一物件出現過的位置合併。演算法定義與 macq 意圖相同，只是正確實作。
  另外 macq 遇到假設不一致時直接 exit(1)；這裡改為把該參數記為 None 並標記衝突，不中止整個程式。
"""
# 【這支程式在做什麼】執行 LOCM：只看動作序列，學出每一類物件的「狀態機」。
# 例：包裹「在某地 → 在車上 → 在某地」。
# LOCM 只知道有這幾個狀態，不知道狀態叫什麼名字；命名在 ontology_build.py 做。
from collections import defaultdict

# macq：提供 LOCM 演算法的現成套件
from macq.core import GroundedAction, ObjectType, PlanningObject
from macq.extract import LOCM
from macq.observation import ActionObservation, ObservedTraceList
from macq.trace import State, Step

# 修補紀錄：會存成 results/macq_patch_note.json，方便之後查改了 macq 哪裡
PATCH_NOTE = {
    "file": "macq/extract/locm.py (macq 0.4.1)",
    "line_916_original": "if end_state != start_state:",
    "line_916_patched": "if end_state != start_state or start_binding != end_binding:",
    "reason": "物件前後在同一個 LOCM 狀態、但狀態參數換成動作的另一個參數時（如 drive-truck 把卡車從 ?from 開到 ?to），"
              "原條件不寫出 effect，導致學出的模型沒有移動效果。",
    "line_878_885": "fluent 快取改為以 (動作, 參數位置, 起/訖) 為 key，避免同名狀態在同一動作內共用並重複附加參數。",
}


# 把 4 條計畫轉成 macq 看得懂的格式。
def build_observations(plans):
    """plans: [(trace_id, [(action, args), ...])]。每條計畫的物件加上前綴後串接成一條序列。
    前綴讓不同計畫的物件互不相同，因此不會跨計畫產生物件的前後轉移（macq LOCM 只吃單一 trace）。"""
    obs, i, steps = [], 0, []
    for tid, plan in plans:
        for k, (name, args) in enumerate(plan):
            # 物件名稱加上計畫編號，例如 S1 的 p1 變成 S1__p1，避免和 S2 的 p1 混成同一個
            objs = [PlanningObject(f"{tid}__{a}", ObjectType("object")) for a in args]
            obs.append(ActionObservation(Step(State(), GroundedAction(name, objs), i)))
            steps.append((tid, k, name, args))
            i += 1
    return ObservedTraceList(observations=[obs]), steps


# ════════ 下面用的例子 ════════
# 都用 H51 的計畫 S1，內容是把包裹 p0 先用飛機、再用卡車送到 l11：
#   1. load-airplane   p0 a5 l00       包裹上飛機
#   2. fly-airplane    a5 l00 l10      飛機飛到 l10
#   3. unload-airplane p0 a5 l10       包裹下飛機
#   4. load-truck      p0 t1 l10       包裹上卡車
#   5. drive-truck     t1 l10 l11 c1   卡車開到 l11
#   6. unload-truck    p0 t1 l11       包裹下卡車
# 「位置」指某個動作的第幾個參數，寫成 load-truck.1（load-truck 的第 1 個參數，也就是包裹）。


# ════════ 物件分類 ════════
# 【做什麼】把物件分類，一類叫一個 sort。
# 【為什麼】LOCM 只看得到 p0、a5、t1 這些名字，不知道誰是包裹、誰是卡車，要自己分。
# 【怎麼分】同一個物件出現過的位置，就是同一類。
#   例：p0 出現在 load-truck.1，也出現在 unload-truck.1 → 這兩個位置是同一類（包裹）
# 【結果】H51 分成 5 類：1＝包裹、2＝飛機、3＝地點、4＝卡車、5＝城市
#   （程式只有編號，中文名稱是我們看了才知道的）
# 【為什麼自己寫】macq 原本的分類有 bug，會把不同類混在一起（檔案開頭的 (3)）。
def infer_sorts(obs_trace):
    """LOCM 物件分類：(動作, 參數位置) 為節點，同一物件出現在兩個位置就合併（union-find）。"""
    # parent 記錄每個位置的「上一層」是誰。一直往上找，最後那個就是這一類的代表。
    # 例：parent[unload-truck.1] = load-truck.1 → unload-truck.1 跟 load-truck.1 同一類
    # 代表的上一層是自己。
    parent = {}

    # 找出位置 x 屬於哪一類（回傳那一類的代表）。
    # 兩個位置的代表相同 → 同一類。
    def find(x):
        # 上一層不是自己 → 還沒找到代表，繼續往上
        while parent[x] != x:
            # 順便縮短路徑，下次找比較快，不影響結果
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    # 每個物件第一次出現在哪個位置。例：first_pos["S1__p0"] = ("load-airplane", 1)
    first_pos = {}
    # 位置出現的先後順序，最後編號時用
    order = []
    # 一個動作一個動作看
    for obs in obs_trace:
        a = obs.action
        # 看這個動作的每個參數。j 從 0 開始，位置從 1 開始，所以要 j + 1
        for j, o in enumerate(a.objects):
            # key＝位置。例：("load-truck", 1)
            key = (a.name, j + 1)
            # 第一次看到這個位置 → 先自己當一類
            if key not in parent:
                parent[key] = key
                order.append(key)
            # 這個物件之前出現過 → 兩個位置屬於同一類，合併
            # 例：看到 unload-airplane 的 p0，之前在 load-airplane.1 出現過
            #     → unload-airplane.1 和 load-airplane.1 合併成同一類
            if o.name in first_pos:
                # r1＝之前那一類的代表，r2＝這個位置那一類的代表
                r1, r2 = find(first_pos[o.name]), find(key)
                # 還不是同一類 → 讓 r2 歸到 r1 底下
                if r1 != r2:
                    parent[r2] = r1
            # 這個物件第一次出現 → 記下位置
            else:
                first_pos[o.name] = key
    # 替每一類編號，從 1 開始（照出現的順序）
    root_id = {}
    for key in order:
        r = find(key)
        # 這一類還沒有編號 → 給下一個號碼
        if r not in root_id:
            root_id[r] = len(root_id) + 1  # 1 起算，0 留給 zero object
    # 回傳每個物件是第幾類。例：{"S1__p0": 1, "S1__a5": 2, "S1__l00": 3, "S1__t1": 4, ...}
    return {o: root_id[find(k)] for o, k in first_pos.items()}


# ════════ 對照用：沒有修補過的 macq ════════
# 正式流程不會用到，只留作比較，可以跳過不看。
# 失敗時不會讓程式停下來，只回傳錯誤訊息。
def run_original_macq(plans):
    """未修補的 macq LOCM，只用來在報告中對照。"""
    # 轉成 macq 看得懂的格式
    otl, _ = build_observations(plans)
    try:
        # 直接執行 macq 的 LOCM
        m = LOCM(otl)
    # macq 遇到矛盾會直接結束程式（exit），這裡攔下來
    except SystemExit:
        return {"error": "macq exit(1)：假設不一致"}
    # 其他錯誤也攔下來
    except Exception as e:  # noqa
        return {"error": repr(e)}
    # 整理每個動作學到的前提（pre）、新增效果（add）、刪除效果（del）
    out = {}
    for a in m.actions:
        out[a.name] = {
            "pre": [str(x) for x in a.positive_preconditions],
            "add": [str(x) for x in a.add_effects],
            "del": [str(x) for x in a.delete_effects],
        }
    return out


# ════════ 【主函式】執行 LOCM ════════
# 【輸入】plans：4 條計畫；patched：要不要用修補版（正式流程都是 True）
# 【流程】
#   ① 轉換格式
#   ② 物件分類
#   ③ 學狀態機（用 macq 原本的步驟）
#   ④ 列出所有學到的狀態
#   ⑤ 把狀態機轉成每個動作的前提和效果
# 【輸出】最後 return 的地方有說明
#
# 【狀態怎麼表示】寫成 (第幾類, 第幾個狀態)，狀態從 0 開始數，沒有名字。
#   H51 的包裹（第 1 類）有 4 個狀態：
#     (1, 0) 在地點（等飛機）    (1, 1) 在飛機上
#     (1, 2) 在地點（等卡車）    (1, 3) 在卡車上
#   卡車（第 4 類）只有 1 個狀態：
#     (4, 0) 在某個地點
#   中文是我們看了才知道的，程式只知道編號。之後 ontology_build.py 才取名字。
def run_locm(plans, patched=True):
    """回傳結構化的 LOCM 結果：
    sorts: {obj_name(含前綴): sort}
    states: {(sort, state): [param_key...]}（param_key 已排序；param_sort 另存）
    aps: {(action, pos1): {...start/end state 與綁定...}}
    schemas: {action: {"arity": n, "pre": [...], "add": [...], "del": [...]}}，字面為 (state_id, (arg_idx...))
    """
    # ──────── ① 轉換格式 ────────
    # 把 4 條計畫接成一條長的動作序列（macq 的 LOCM 一次只吃一條）
    otl, steps = build_observations(plans)
    # otl 裡只有一條，拿出來
    obs_trace = otl[0]

    # ──────── ② 物件分類 ────────
    # 用上面的 infer_sorts。patched=False 才用 macq 有 bug 的版本（對照用）
    sorts = infer_sorts(obs_trace) if patched else LOCM._get_sorts(obs_trace)

    # ──────── ③ 學狀態機 ────────
    # 這四行都是呼叫 macq 原本的步驟。
    #
    # _step1：學出每一類物件有哪些狀態
    #   先假設每個位置都有自己的「動作前」和「動作後」兩個狀態，給不同編號：
    #     load-airplane.1：1 → 2      unload-airplane.1：3 → 4
    #     load-truck.1   ：5 → 6      unload-truck.1   ：7 → 8
    #   再看同一個物件連續做了哪兩個動作，前一個的「後」就是下一個的「前」，合併起來：
    #     p0 上飛機後接著下飛機 → 2 和 3 是同一個狀態（在飛機上）
    #     p0 下飛機後接著上卡車 → 4 和 5 是同一個狀態（在地點）
    #     p0 上卡車後接著下卡車 → 6 和 7 是同一個狀態（在卡車上）
    #   別的計畫有包裹下卡車後接著上飛機 → 8 和 1 也是同一個狀態
    #   最後剩 4 個狀態：{8,1}、{2,3}、{4,5}、{6,7}
    #   回傳三個東西：
    #     TS               ：每個物件依序做了哪些動作
    #     ap_state_pointers：每個位置的動作前、動作後編號，例如 load-truck.1：5 → 6
    #     OS               ：合併後的狀態，例如第 1 類是 [{8,1}, {2,3}, {4,5}, {6,7}]
    TS, ap_state_pointers, OS = LOCM._step1(obs_trace, sorts)
    # _step3：猜狀態要記住哪些東西，這種猜測叫「假設」
    #   例：load-truck(p0, t1, l10) 之後是 unload-truck(p0, t1, l11)，兩次都是 t1
    #       → 猜「在卡車上」這個狀態，要記得是哪一台卡車
    #   只要有一次不是同一台，就推翻這個假設。
    HS = LOCM._step3(TS, ap_state_pointers, OS, sorts)
    # _step4：把說同一件事的假設合併，變成狀態的參數
    #   例：「在某個地點」從好幾組動作都猜到要記地點，合併成同一個參數
    bindings = LOCM._step4(HS)
    # _step5：刪掉不可靠的參數
    #   例：進入某個狀態的動作，有的會設定這個參數、有的不會 → 刪掉這個參數
    bindings = LOCM._step5(HS, bindings)

    # LOCM 另外有一個虛擬物件（zero object，0 號），假裝每個動作它都參加，
    # 用來學「手是空的」這種和任何物件都無關的狀態。
    # Logistics 用不到這種狀態：30 案中 25 案的 0 號是空的，在這裡拿掉；
    # 另外 5 案（H34、H48、H49、H52、H55）有學到，但後面也會跳過，不影響結果。
    # 先複製一份再改，不動到 macq 回傳的資料。
    OS = dict(OS)
    ap_state_pointers = dict(ap_state_pointers)
    if not OS.get(0):
        OS.pop(0, None)
        ap_state_pointers.pop(0, None)

    # ── 整理每個狀態有哪些參數 ──
    # sparams[第幾類][第幾個狀態][參數編號] = (參數是第幾類, 支持它的假設)
    # 例：sparams[4][0][0] = (3, [...])
    #     卡車（第 4 類）的狀態 0，參數 0 是地點（第 3 類）→ 也就是「卡車在某個地點」
    sparams = defaultdict(dict)
    # 一類一類看
    for sort in bindings:
        # 這一類的每個狀態
        for state in bindings[sort]:
            # 這個狀態有哪些參數編號（去掉重複、排序）
            keys = sorted({b.param for b in bindings[sort][state]})
            d = {}
            for key in keys:
                # 支持這個參數的所有假設
                hyps = [b.hypothesis for b in bindings[sort][state] if b.param == key]
                # G_＝假設裡這個參數是第幾類。正常只有一種；萬一有好幾種，取編號最小的
                gs = {h.G_ for h in hyps}
                d[key] = (sorted(gs)[0], hyps)
            sparams[sort][state] = d

    # 記錄有矛盾的地方
    conflicts = []

    # ── 小工具：狀態的參數，對應到動作的第幾個參數 ──
    # 例：卡車的狀態是「在某個地點」，這個地點在 drive-truck 裡是哪個參數？
    #   drive-truck 的參數（從 0 開始數）：0 ?truck、1 ?loc-from、2 ?loc-to、3 ?city
    #   開車前（start）在 ?loc-from → 第 1 個
    #   開車後（end）  在 ?loc-to   → 第 2 個
    # 輸入：
    #   sort、state：第幾類的第幾個狀態
    #   ap         ：哪個位置，例如 drive-truck.1
    #   side       ："start"＝動作前，"end"＝動作後
    # 輸出：[(參數編號, 動作的第幾個參數), ...]
    #   開車前 → [(0, 1)]，開車後 → [(0, 2)]
    def binding_for(sort, state, ap, side):
        """side='start' 用 hyp.C==ap 的 l_；side='end' 用 hyp.B==ap 的 k_。回傳 [(key, idx0 或 None)]"""
        res = []
        # 這個狀態的每個參數都找一次（key＝參數編號，psort＝參數是第幾類，這裡沒用到）
        for key, (psort, hyps) in sparams.get(sort, {}).get(state, {}).items():
            # 收集所有可能的答案
            idxs = set()
            # 每個假設 h 都是「動作 B → 這個狀態 → 動作 C」：
            #   h.B ：進入這個狀態的動作，h.k_＝參數在 B 的第幾個（從 1 數）
            #   h.C ：離開這個狀態的動作，h.l_＝參數在 C 的第幾個（從 1 數）
            # 例：load-truck → 卡車在某地 → drive-truck
            #     B＝load-truck，地點在第 3 個（k_＝3）；C＝drive-truck，地點在第 2 個（l_＝2）
            for h in hyps:
                # 問動作前：這個動作是離開狀態的那個（C）→ 看 l_
                if side == "start" and h.C == ap:
                    idxs.add(h.l_)
                # 問動作後：這個動作是進入狀態的那個（B）→ 看 k_
                if side == "end" and h.B == ap:
                    idxs.add(h.k_)
            # 剛好一種可能 → 確定
            # macq 從 1 開始數，我們從 0 開始，所以減 1
            if len(idxs) == 1:
                res.append((key, next(iter(idxs)) - 1))
            else:
                # 有好幾種可能 → 記為矛盾
                if len(idxs) > 1:
                    conflicts.append({"ap": repr(ap), "state": state, "key": key, "candidates": sorted(idxs)})
                # 矛盾或完全找不到 → 都填 None，之後會標成「參數缺失」，不拿來當規則
                res.append((key, None))
        return res

    # ──────── ④ 列出所有學到的狀態 ────────
    # states[(第幾類, 第幾個狀態)] = {參數編號: 參數是第幾類}
    # H51 的例子：
    #   (1, 3): {0: 4}   包裹的狀態 3，要記住一台卡車（第 4 類）→ 在卡車上
    #   (4, 0): {0: 3}   卡車的狀態 0，要記住一個地點（第 3 類）→ 在某個地點
    #   (3, 0): {}       地點的狀態 0，不用記東西
    states = {}
    for sort, sets in OS.items():
        # 0 號是虛擬物件，跳過
        if sort == 0:
            continue
        for s in range(len(sets)):
            # v[0]＝參數是第幾類
            states[(sort, s)] = {k: v[0] for k, v in sparams.get(sort, {}).get(s, {}).items()}

    # aps：每個位置在動作前後的狀態；schemas：每個動作的前提和效果。⑤ 會填進去
    aps = {}
    schemas = {}
    # 每個動作有幾個參數：看過的最大位置就是。例：drive-truck 最大到第 4 個 → 4 個參數
    arity = defaultdict(int)
    for sort in ap_state_pointers:
        for ap in ap_state_pointers[sort]:
            arity[ap.action.name] = max(arity[ap.action.name], ap.pos)

    # ──────── ⑤ 把狀態機轉成每個動作的前提和效果 ────────
    # 想法：
    #   動作前的狀態 → 前提（pre）
    #   動作後狀態變了 → 刪除舊的（del）、新增新的（add）
    # 這一步就是 macq 的「第 7 步」，我們修補的 bug (1)、(2) 都在這裡。

    # 虛擬物件有幾個狀態，只記錄數量
    zero_states = len(OS.get(0, []))
    for sort in ap_state_pointers:
        if sort == 0:  # zero object 的狀態機不對應任何參數，不寫入 schema（另記狀態數）
            continue
        # 這一類的每個位置都做一次。ap＝位置，ptr＝動作前後的編號
        # 例：ap＝load-truck.1（包裹），ptr＝5 → 6
        for ap, ptr in ap_state_pointers[sort].items():
            # 把編號換成第幾個狀態。st＝動作前，en＝動作後
            # 例：5 在 {4,5} 裡，是狀態 2；6 在 {6,7} 裡，是狀態 3 → st＝2、en＝3
            st, en = LOCM._pointer_to_set(OS[sort], ptr.start, ptr.end)
            # 狀態的參數對應到動作的第幾個參數。sb＝動作前，eb＝動作後
            # load-truck 的參數（從 0 數）：0 ?obj、1 ?truck、2 ?loc
            # 例：動作前「在某個地點」，地點是 ?loc     → sb＝[(0, 2)]
            #     動作後「在某台卡車」，卡車是 ?truck   → eb＝[(0, 1)]
            sb = binding_for(sort, st, ap, "start")
            eb = binding_for(sort, en, ap, "end")
            # name＝動作名稱；pos0＝這個位置從 0 開始數是第幾個（macq 從 1 開始，所以減 1）
            name, pos0 = ap.action.name, ap.pos - 1
            # 記下這個位置的動作前後，ontology_build.py 取名字時會用到
            aps[(name, ap.pos)] = {"sort": sort, "start": st, "end": en,
                                   "start_binding": sb, "end_binding": eb}
            # 取出這個動作的前提和效果清單；第一次看到這個動作，就先建一份空的
            sch = schemas.setdefault(name, {"arity": arity[name], "pre": [], "add": [], "del": []})
            # 組成一條，寫成 (狀態, 用到動作的哪些參數)。主角放第一個，後面接狀態的參數。
            # 例（load-truck 的包裹）：
            #   動作前 start_lit＝((1, 2), (0, 2)) → 狀態 (1, 2) 用到 ?obj、?loc   ＝ 包裹在地點
            #   動作後 end_lit  ＝((1, 3), (0, 1)) → 狀態 (1, 3) 用到 ?obj、?truck ＝ 包裹在卡車上
            # 每個位置各自建一條，不共用（修補 bug (2)）
            start_lit = ((sort, st), (pos0,) + tuple(i for _, i in sb))
            end_lit = ((sort, en), (pos0,) + tuple(i for _, i in eb))
            # 動作前的狀態 → 就是這個動作的前提
            # 例：load-truck 的前提：包裹在 ?loc
            # 不管動作後有沒有改變，前提都要寫
            sch["pre"].append({"state": (sort, st), "args": start_lit[1], "pos": ap.pos, "role": "start"})

            # 判斷有沒有改變（修補 bug (1)）。有兩種改變：
            #   狀態不同          例：load-truck 的包裹，狀態 2 → 3（在地點 → 在卡車上）
            #   狀態相同、參數換了 例：drive-truck 的卡車，都是狀態 0，但地點從 ?loc-from 換成 ?loc-to
            # 沒有改變的例子：load-truck 的卡車，前後都是狀態 0，地點都是 ?loc
            if patched:
                changed = (en != st) or ([i for _, i in sb] != [i for _, i in eb])
            else:
                # 原版只看狀態，所以卡車移動會被當成沒有改變
                changed = en != st  # macq 原始第 916 行
            # 有改變 → 刪除舊狀態、新增新狀態
            # 例：drive-truck → 刪除「卡車在 ?loc-from」、新增「卡車在 ?loc-to」
            if changed:
                sch["del"].append({"state": (sort, st), "args": start_lit[1], "pos": ap.pos, "role": "start"})
                sch["add"].append({"state": (sort, en), "args": end_lit[1], "pos": ap.pos, "role": "end"})

    # ──────── 回傳結果 ────────
    #   sorts             ：每個物件是第幾類，例如 S1__p0 → 1
    #   states            ：學到的所有狀態（④）
    #   aps               ：每個位置在動作前後的狀態（⑤）
    #   schemas           ：每個動作的前提和效果（⑤），之後就是草稿的內容
    #   conflicts         ：有矛盾的地方，H51 沒有
    #   steps             ：4 條計畫接起來的動作清單
    #   zero_object_states：虛擬物件有幾個狀態，只是記錄，後面不會用到
    # 交給 ontology_build.py，下一步是幫狀態取名字。
    obj_sort = {o: s for o, s in sorts.items()}
    return {"sorts": obj_sort, "states": states, "aps": aps, "schemas": schemas,
            "conflicts": conflicts, "steps": steps, "zero_object_states": zero_states}
