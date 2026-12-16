# 【這支程式在做什麼】改過的「動到固定的事」。
#
# 原本（v3）：草稿說永遠不變的詞，效果卻拿掉或加上它 → 那一行可疑。
# 問題：handempty（手是空的）、empty-ferry（船是空的）這種後面不帶東西的詞，
#       LOCM 只會追蹤「東西」，所以完全學不到它們，草稿就誤以為它們永遠不變。
#       結果 Blocksworld 標了 87 行只對 1 行，Ferry 標了 28 行只對 2 行。
# 改法：後面不帶東西的詞，草稿本來就沒有資訊，跳過不判斷。其他照舊。
import new_rules  # v3 的程式，只借用


def touches_static(rows, draft, preds):
    found = new_rules.touches_static(rows, draft, preds)
    return {k: why for k, why in found.items()
            if preds.get(next(r["_lit"][0] for r in rows if r["assertion_id"] == k)) != 0}
