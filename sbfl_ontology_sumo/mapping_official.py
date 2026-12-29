# 【這支程式在做什麼】做法 A：用 SUMO 官方的對照表，加上一張小對照表，把 Domain 的詞對到 SUMO。
#
# 只用名稱：錯誤 Domain 的 :types、:predicates、動作名稱和參數，加上草稿裡「每次都成立」的單格詞
# （例如 Logistics 的 ?loc 每次都有 (location ?loc)，所以 ?loc 也查 location 這個字）。
# 不看錯誤 Domain 的前提和效果，也不看答案。
#
# 【自己的設計】小對照表：at、in 是介系詞，SUMO 官方對照表沒有收，所以自己定：
#   (at X P) ＝ SUMO 的 located：X 在地方 P
#   (in X V) ＝ X 在交通工具（或容器）V 裡面（SUMO 的 contains 反過來）
#   跑之前就定好，之後不改。
#
# 【改過一次，2026-12-16】A2（typed_only=True）：Domain 有寫型別時，只看型別名稱。
#   原因：做法 A 跑完（還沒對答案）看到 rovers 標了 118 行 (at ?r ?x)，
#   因為草稿的單格詞（例如 equipped_for_soil_analysis）把 waypoint 判成「其他東西」。
#   這是看到標記數量後才改的，A 照原樣保留、一起報告。
from sumo_kb import noun_category, verb_kind, words

SMALL_TABLE = {"at": "located", "in": "inside"}


# 一個參數是哪一類：每個字各查一次。交通工具和地方都有 → 不知道；查不到 → 不知道
def param_category(ws):
    cats = {c for w in ws if (c := noun_category(w))}
    strong = cats & {"VEHICLE", "PLACE"}
    if len(strong) > 1:
        return None
    return next(iter(strong)) if strong else ("OTHER" if cats else None)


def build(vocab, draft, typed_only=False):
    unary = {}   # 草稿裡每次都成立的單格詞：(動作, 參數位置) → [詞]
    for a, ent in draft["actions"].items():
        for e in ent["requires"]:
            if e["status"] == "靜態" and len(e["alternatives_idx"][0]) == 1:
                unary.setdefault((a, e["alternatives_idx"][0][0]), []).append(e["predicate"])
    actions = {}
    for a, params in vocab["actions"].items():
        a = a.lower()
        cats = {}
        for i, (p, t) in enumerate(params):
            if typed_only and t and t != "object":
                ws = words(t)
            else:
                ws = words(p) + (words(t) if t and t != "object" else []) + [w for u in unary.get((a, i), []) for w in words(u)]
            cats[p.lower()] = {"words": ws, "category": param_category(ws)}
        verb = words(a)[0] if words(a) else ""
        actions[a] = {"verb": verb, "kind": verb_kind(verb), "params": cats}
    preds = {p.lower(): len(v) for p, v in vocab["predicates"].items()}
    relations = {p: r for p, r in SMALL_TABLE.items() if preds.get(p) == 2}
    return {"method": "official_typed" if typed_only else "official", "actions": actions, "relations": relations}
