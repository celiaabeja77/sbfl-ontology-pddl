# 【這支程式在做什麼】改動二：刪掉草稿裡「拿掉又加回」的條件。
#
# 【問題】
# LOCM 把「地方」誤分成兩個狀態（甲、乙），以為卡車開走時，出發地從甲變成乙。
# 所以草稿寫了：拿掉甲、加上乙。
# 後來取名字時，甲和乙都叫 location，就變成：
#   拿掉 (location ?loc-from)
#   加上 (location ?loc-from)
# 意思是「這裡不是地方了」又「這裡是地方」，等於什麼都沒變，是錯的。
#
# 【做法】
# 同一個動作裡，「拿掉」和「加上」有一模一樣的一條，就兩條一起刪掉。
# 只看已經取好名字的條目，其他的不動。
import copy

NAMED = "已命名"


# 一條條目的「長相」：名字＋用到動作的哪幾個參數。長相一樣就是同一條。
def key(e):
    return e["predicate"], tuple(tuple(x) for x in e["alternatives_idx"])


# 回傳（刪過的新草稿, 刪掉了哪些）。原本的草稿不會被改到。
def clean(draft):
    new = copy.deepcopy(draft)
    removed = []
    for a, act in sorted(new["actions"].items()):
        # 這個動作裡，已命名的「加上」和「拿掉」各有哪些
        adds = {key(e) for e in act["adds"] if e["status"] == NAMED}
        dels = {key(e) for e in act["deletes"] if e["status"] == NAMED}
        # 兩邊都有的，就是「拿掉又加回」
        both = adds & dels
        if not both:
            continue
        # 兩邊都刪掉
        act["adds"] = [e for e in act["adds"] if not (e["status"] == NAMED and key(e) in both)]
        act["deletes"] = [e for e in act["deletes"] if not (e["status"] == NAMED and key(e) in both)]
        for pred, alts in sorted(both):
            params = act["parameters"]
            removed.append({"action": a, "literal": "(" + " ".join([pred] + [params[i] for i in alts[0]]) + ")"})
    return new, removed
