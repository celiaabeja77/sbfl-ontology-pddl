# 【這支程式在做什麼】把每一版的排名方法集中寫在一起，規則全部照搬，一條都不改。
#
# 每一行的分數是三個數字，先比第一個，一樣再比第二個，再比第三個：
#   （位置錯誤, 其他可疑, 規則 1～5 的分數）
# 位置錯誤＝類別、階層、狀態；其他可疑＝唯一狀態、拿掉又加回、動到固定的事。
#
# 唯一的新寫法（只是為了跑得起來，不是改規則）：
#   規則 1～5 和各種檢查原本不認得「前提是否定」的行（例如手上「沒有」東西），
#   這種行不套規則，分數一律是 (0, 0, 0)，只用 SBFL 排。
import csv

import clean_draft      # 階層版：刪草稿裡「拿掉又加回」
import fixed_static     # v5：改過的「動到固定的事」
import hierarchy        # 階層版：規則「階層」
import locm_rules       # LOCM 規則版：類別、唯一狀態
import new_rules        # v3：拿掉又加回、動到固定的事、修好的規則 2
import rerank           # 原本的規則 1～5
import state_check      # v4：狀態
from rank_lines import rank

# 方法代號 → 說明
LABEL = {"sbfl": "SBFL-only", "base": "規則 1～5", "locm": "LOCM 規則版", "hier": "階層版",
         "v3": "v3", "v4": "v4", "v5_keep": "v5（留唯一狀態）", "v5_drop": "v5（關掉唯一狀態）"}


# 讀 SBFL 的候選清單。「前提是否定」的行另外放，不交給規則。
def load_rows(sbfl_dir, case, dom):
    path = sbfl_dir / case / "ranking_blind.csv"
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    neg = [r for r in rows if r["component_type"] == "precondition_negative"]
    if not neg:
        rerank.SBFL = sbfl_dir
        return rerank.load_candidates(case, dom), []
    # 有否定前提：先寫一份不含它們的清單給原本的程式讀
    tmp = sbfl_dir / "_rules_input"
    (tmp / case).mkdir(parents=True, exist_ok=True)
    with open(tmp / case / "ranking_blind.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(r for r in rows if r["component_type"] != "precondition_negative")
    rerank.SBFL = tmp
    pos = rerank.load_candidates(case, dom)
    for r in neg:
        r["ochiai"], r["_part"], r["_lit"], r["_action"] = float(r["ochiai"]), "neg_pre", None, r["action"].lower()
    return pos, neg


# 所有檢查跑一次，回傳 (各行被哪些規則標了, 三種規則 1～5 分數, 改過的動到固定的事)
def check(rows, draft, dom, plans, problems, preds, params):
    cleaned, _ = clean_draft.clean(draft)
    h = hierarchy.build(draft, plans, problems, preds)
    _, _, label = locm_rules.learn(draft)
    flags = {k: dict(v) for k, v in locm_rules.violations(rows, draft, params).items()}
    for name, found in (("階層", hierarchy.violations(rows, draft, h, label)),
                        ("拿掉又加回", new_rules.delete_then_add(rows)),
                        ("動到固定的事", new_rules.touches_static(rows, draft, preds)),
                        ("狀態", state_check.violations(rows, draft))):
        for k, why in found.items():
            flags.setdefault(k, {})[name] = why
    count = lambda p: {k: len(v) for k, v in p.items()}  # noqa: E731
    base = {"orig": count(rerank.reason(rows, draft, dom, True)[0]),
            "clean": count(rerank.reason(rows, cleaned, dom, True)[0]),
            "fixed": count(new_rules.reason_fixed(rows, cleaned, dom, True))}
    return flags, base, set(fixed_static.touches_static(rows, draft, preds))


# 某個方法下，一行的分數
def score_of(m, k, flags, base, fixed):
    f = dict(flags.get(k, {}))
    has = lambda *names: int(any(n in f for n in names))  # noqa: E731
    if m == "sbfl":
        return (0, 0, 0)
    if m == "base":
        return (0, 0, base["orig"].get(k, 0))
    if m == "locm":
        return (0, has("類別", "唯一狀態"), base["orig"].get(k, 0))
    if m == "hier":
        return (0, has("類別", "唯一狀態", "階層"), base["clean"].get(k, 0))
    if m == "v3":
        return (has("類別", "階層"), has("唯一狀態", "拿掉又加回", "動到固定的事"), base["fixed"].get(k, 0))
    if m == "v4":
        return (has("類別", "階層", "狀態"), has("唯一狀態", "拿掉又加回", "動到固定的事"), base["fixed"].get(k, 0))
    # v5：動到固定的事只算改過的；v5_drop 再關掉唯一狀態
    if k not in fixed:
        f.pop("動到固定的事", None)
    if m == "v5_drop":
        f.pop("唯一狀態", None)
    return (has("類別", "階層", "狀態"), has("唯一狀態", "拿掉又加回", "動到固定的事"), base["fixed"].get(k, 0))


# 一個方法的排名：回傳 [(行, 最好名次, 最差名次)]
def ranking(m, pos, neg, flags, base, fixed):
    score = {r["assertion_id"]: score_of(m, r["assertion_id"], flags, base, fixed) for r in pos}
    score |= {r["assertion_id"]: (0, 0, 0) for r in neg}
    return rank(pos + neg, True, score), score
