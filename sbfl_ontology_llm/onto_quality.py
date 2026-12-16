"""Ontology 品質評估函式（只由 evaluate.py 匯入；本檔不讀任何檔案）。

複製自 sbfl_ontology_code/onto_quality.py，修改：
  - eval_A：LLM命名 視同已命名；LLM剔除 的條目已從模型移除，不計入學出條數。
  - eval_naming：接受 plan_4.4+llm* 的 config；LLM命名 的狀態另外計數，並依 confidence 分組。
  - 新增 eval_drop：子任務 B 剔除的靜態條件與正確 Domain 比對。
  - 刪除原本的 main、eval_B、eval_C（main 會自行讀真值；本資料夾只讓 evaluate.py 讀真值）。
"""
# 【這支程式在做什麼】評估草稿品質的三個函式，由 evaluate.py 呼叫：
#   eval_A       草稿的 Precision／Recall
#   eval_naming  狀態的名字取得對不對
#   eval_drop    LLM 剔除得對不對
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# 正確 Domain 的欄位 → 草稿的欄位
SECS = [("pre", "requires"), ("add", "adds"), ("del", "deletes")]
# 有名字、可以拿來比對的標籤
NAMED_OK = {"已命名", "不確定", "靜態", "LLM命名"}
# 已經被剔除、不列入計算的標籤
REMOVED = {"LLM剔除"}
NAMING_CONFIGS = {"step123", "plan_4.4", "plan_4.4+llmA", "plan_4.4+llmB", "plan_4.4+llmAB"}


# （目前沒有用到）
def lit_key(e):
    return e["predicate"]


# 把草稿的一條轉成可比對的形式；未命名的沒辦法比對，所以一定算錯
def entry_alts(e):
    """回傳此條目可比對的 (pred, args) 集合；未命名/匿名/參數缺失 -> 空集合（永遠比對不到）。"""
    if e["status"] not in NAMED_OK:
        return set()
    return {(e["predicate"], tuple(a)) for a in e["alternatives_idx"] if None not in a}


# （目前沒有用到）
def parse_assertion(s, params):
    if s is None:
        return None
    s = s.strip().lower()
    neg = s.startswith("(not")
    toks = re.findall(r"[^\s()]+", s)
    if neg:
        toks = toks[1:]
    idx = {p: i for i, p in enumerate(params)}
    return neg, (toks[0], tuple(idx[a] for a in toks[1:]))


# ---------------------------------------------------------------- A
# 算草稿的 Precision 和 Recall：
#   Precision＝寫對的條數 ÷ 草稿寫的條數（寫出來的有幾成是對的）
#   Recall  ＝找到的條數 ÷ 正確 Domain 的條數（該有的有幾成被找到）
def eval_A(onto, correct, dyn_preds):
    """precision/recall：學出的字面 vs 正確 Domain。不確定條目的每個順序都算一條學出的字面（嚴格）。"""
    cnt = {k: defaultdict(int) for k in ("dynamic", "static", "all")}
    for a, cact in correct.items():
        oact = onto["actions"].get(a)
        for sec, osec in SECS:
            # gold：正確 Domain 在這個動作、這個部位的所有條目
            gold = cact[sec]
            learned_units = []  # (matchable set, is_dyn_guess)
            if oact:
                for e in oact[osec]:
                    # 被 LLM 剔除的不算
                    if e["status"] in REMOVED:
                        continue
                    alts = entry_alts(e)
                    if not alts:
                        # 未命名：算一條學出的字面，類別依其來源（LOCM -> 動態）
                        learned_units.append((None, "dynamic" if e["source"] == "LOCM" else "static"))
                    else:
                        for al in alts:
                            learned_units.append((al, "dynamic" if al[0] in dyn_preds else "static"))
            # 逐條和正確 Domain 比對。
            # 注意：草稿重複寫同一條時，tp（寫對的條數）每次都算，gold_found（找到的條數）只算一次。
            matched_gold = set()
            for al, cls in learned_units:
                ok = al is not None and al in gold
                for k in (cls, "all"):
                    cnt[k]["learned"] += 1
                    cnt[k]["tp_learned"] += int(ok)
                if ok:
                    matched_gold.add(al)
            # 反過來看：正確 Domain 的每一條，草稿有沒有找到
            for g in gold:
                cls = "dynamic" if g[0] in dyn_preds else "static"
                for k in (cls, "all"):
                    cnt[k]["gold"] += 1
                    cnt[k]["tp_gold"] += int(g in matched_gold)
    out = {}
    for k, c in cnt.items():
        p = c["tp_learned"] / c["learned"] if c["learned"] else None
        r = c["tp_gold"] / c["gold"] if c["gold"] else None
        out[k] = {"learned": c["learned"], "tp": c["tp_learned"], "gold": c["gold"],
                  "gold_found": c["tp_gold"], "precision": p, "recall": r}
    return out


# 檢查狀態的名字取得對不對：這個狀態產生的每一條都要正確，才算取對。
def eval_naming(onto, correct):
    """狀態命名正確：該狀態產生的所有字面（任一動作、任一部位）都在正確 Domain 的同一部位。"""
    if onto["config"] not in NAMING_CONFIGS:
        return None
    # 收集每個狀態在各動作產生了哪些條目
    gen = defaultdict(list)  # state id -> [(action, sec, alts)]
    for a, oact in onto["actions"].items():
        for sec, osec in SECS:
            for e in oact[osec]:
                if e["source"] == "LOCM":
                    gen[e["state"]].append((a, sec, e))
    res = {"states": 0, "named_certain": 0, "uncertain": 0, "unnamed": 0,
           "certain_correct": 0, "uncertain_has_correct_order": 0,
           "llm_named": 0, "llm_correct": 0, "llm_by_confidence": {}, "unnamed_llm_no_predicate": 0,
           "unnamed_llm_rejected": 0, "details": []}
    for s in onto["states"]:
        res["states"] += 1
        uses = gen.get(s["id"], [])
        d = {"state": s["id"], "name": s["name"], "status": s["status"], "method": s["method"]}
        # 未命名的狀態：分別記錄 LLM 是答「不對應」，還是答案沒通過驗證
        if s["status"] == "未命名":
            res["unnamed"] += 1
            res["unnamed_llm_no_predicate"] += int(s.get("llm_decision") == "no_predicate")
            res["unnamed_llm_rejected"] += int(s.get("llm_decision") == "rejected")
        else:
            # 有名字的狀態：每種參數順序各檢查一次
            perms_ok = []
            for alt_i, perm in enumerate(s["perms"]):
                good = True
                for a, sec, e in uses:
                    # 條目的 alternatives 與狀態的 perms 依相同順序產生
                    args = e["alternatives_idx"][alt_i]
                    if None in args or (s["name"], tuple(args)) not in correct.get(a, {}).get(sec, set()):
                        good = False
                perms_ok.append(good)
            d["perm_correct"] = perms_ok
            if s["status"] == "已命名":
                res["named_certain"] += 1
                res["certain_correct"] += int(all(perms_ok) and bool(uses))
            elif s["status"] == "LLM命名":
                ok = int(all(perms_ok) and bool(uses))
                res["llm_named"] += 1
                res["llm_correct"] += ok
                c = res["llm_by_confidence"].setdefault(s.get("llm_confidence") or "未填", [0, 0])
                c[0] += 1
                c[1] += ok
                d["llm_confidence"] = s.get("llm_confidence")
                d["correct"] = bool(ok)
            else:
                res["uncertain"] += 1
                res["uncertain_has_correct_order"] += int(any(perms_ok) and bool(uses))
        res["details"].append(d)
    return res


# ---------------------------------------------------------------- 子任務 B：剔除靜態條件
# 檢查 LLM 剔除得對不對。
def eval_drop(base, llm, correct):
    """base 中每條靜態 requires 在 llm 版本是否被剔除，與正確 Domain 的 precondition 比對。"""
    res = {"static": 0, "static_absent_in_correct": 0, "dropped": 0, "dropped_absent_in_correct": 0,
           "wrong_drops": [], "right_drops": [], "kept_but_absent": []}
    for a, bact in base["actions"].items():
        lact = llm["actions"][a]
        bst = [e for e in bact["requires"] if e["status"] == "靜態"]
        lst = [e for e in lact["requires"] if e["status"] in ("靜態", "LLM剔除")]
        # 草稿原本的靜態前提，和 LLM 處理後的同一條，一對一比較
        for be, le in zip(bst, lst):
            lit = (be["predicate"], tuple(be["alternatives_idx"][0]))
            text = f"{a} ({' '.join([be['predicate']] + be['alternatives'][0])})"
            # absent：正確 Domain 沒有這一條（代表是巧合，該刪）
            absent = lit not in correct.get(a, {}).get("pre", set())
            dropped = le["status"] == "LLM剔除"
            res["static"] += 1
            res["static_absent_in_correct"] += absent
            res["dropped"] += dropped
            res["dropped_absent_in_correct"] += dropped and absent
            # 分成三種：刪錯（真的卻被刪）、刪對（巧合被刪）、該刪沒刪
            if dropped and not absent:
                res["wrong_drops"].append(text)
            elif dropped:
                res["right_drops"].append(text)
            elif absent:
                res["kept_but_absent"].append(text)
    return res
