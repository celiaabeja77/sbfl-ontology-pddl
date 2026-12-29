# 【這支程式在做什麼】兩條新規則：少了前提、少了刪除。
# 規則內容在看任何反例結果之前就鎖住了（見 反例_要改什麼.md 第 6 節，2026-12-18），這裡照文字寫，不另外調整。
#
# 【自己的設計】兩條規則都「不看名字」，只看草稿記的「第幾個參數」（tracked_idx）。
#   理由：LOCM 學出的狀態常常取不到名字（例如 barman 15 個狀態都沒有名字），
#   用名字比對的話大部分 domain 用不上。
# 【參考文獻】「草稿說動作前要在某狀態」「動作後離開某狀態」來自 LOCM 的狀態機
#   （Cresswell, McCluskey & West 2013）：每個參數在動作前後各處在一個狀態。
#
# 讀的東西：
#   - 草稿 ontology_base.json（只從正確的計畫學出來）
#   - 錯誤 Domain 的前提和效果：這是「檢查」階段，和其他檢查一樣可以讀；草稿建構時仍然不讀。


def _lower(dom):
    """動作名稱一律小寫（driverlog 的 Domain 是大寫，草稿是小寫）。"""
    return {a.lower(): act for a, act in dom.items()}


def missing_slots(draft, dom):
    """
    回傳 {空位編號: 理由}。空位編號是「動作.precondition_slot」或「動作.delete_effect_slot」，
    動作名稱照錯誤 Domain 的寫法（大小寫一樣），和 SBFL 名單的編號相同。
    dom 是 pddl_io.read_domain_full 的結果：每個動作的 pre / del 用參數位置表示，例如 ("at", (0, 1))。
    """
    low = _lower(dom)
    name = {a.lower(): a for a in dom}
    # 會變動的條件：出現在錯誤 Domain 任何一個動作的新增或刪除效果裡
    dynamic = {p for act in dom.values() for p, _ in act["add"] | act["del"]}
    flags = {}
    for a, act in draft["actions"].items():
        d = low.get(a.lower())
        if d is None:
            continue
        # 新規則一：少了前提
        for e in act["requires"]:
            if e["source"] != "LOCM" or e["tracked_idx"] is None:
                continue
            k = e["tracked_idx"]
            if not any(p in dynamic and k in args for p, args in d["pre"]):  # 只看不是 not 的前提
                flags.setdefault(f"{name[a.lower()]}.precondition_slot", []).append(
                    f"草稿說第 {k} 個參數 {d['params'][k]} 動作前要在 {e['state']}，前提卻沒有會變動的條件提到它")
        # 新規則二：少了刪除
        for e in act["deletes"]:
            if e["source"] != "LOCM" or e["tracked_idx"] is None:
                continue
            k = e["tracked_idx"]
            if not any(k in args for _, args in d["del"]):
                flags.setdefault(f"{name[a.lower()]}.delete_effect_slot", []).append(
                    f"草稿說第 {k} 個參數 {d['params'][k]} 動作後離開 {e['state']}，刪除效果卻沒有提到它")
    # 同一個空位不管被幾筆抓到，只算一次（理由全部留著給人看）
    return flags
