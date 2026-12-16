"""計畫書 4.5：Ontology 推理與重排（不讀真值）。

輸入：
  - SBFL 現有結果 ranking_blind.csv（不重算）
  - results/Hxx/ontology.json（ontology_build.py 產生，學完固定）
  - 錯誤 Domain（要被診斷的對象；讀它的 assertion 才能和約束比對）
  - results/Hxx/ontology_{base,llmA,llmB,llmAB}[_anon].json（建構後固定）
輸出：results/Hxx/ranking_{method}.csv、results/Hxx/reasoning.json、results/methods.json

規則（只對 SBFL 最高分同分群組重排，群組外不變）：
  對每條學到的約束 <a, 部位, l>：
  (1) 錯誤 Domain 的 a 在該部位有 l → 滿足，不加分
  (2) 沒有 l，但該部位恰好一條 literal 參數相同、predicate 不同 → 疑似替換，那條加分
  (3) 完全找不到對應，且約束屬於 add → a 的 add effect 空位加分
  (4) 多條可能對應 → 不加分
  (5) 刪除規則：學到某事實在動作後仍成立（需要且未刪除），Domain 卻刪除它 → 該 delete effect 加分
      （看過同一批 30 案結果後才加入，未用保留集驗證）
  候選 Ontology 分數 = 它所違反約束的支持計畫聯集數

方法：sbfl；base_r14（規則 1～4，非 LLM，= 舊 plan）；base（規則 1～5，非 LLM，= 舊 plan_del）；
      llmA／llmB／llmAB（規則 1～5，＋LLM 命名／＋LLM 剔除靜態／兩者）；有 _anon 檔時另加匿名化版本。
約束可用的 status：base 系列 {已命名, 靜態}；llmA、llmAB 再加 LLM命名；LLM剔除 一律不用。
"""
# 【這支程式在做什麼】草稿已經固定，這裡拿草稿檢查錯誤 Domain，重新排 SBFL 的名次。
# 核心想法：錯誤 Domain 和草稿「不一致」的地方比較可疑，加分；一致的地方不加分也不扣分。
# 只重排 SBFL 並列第一的那一群，其他行的名次不變。
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paths import DATA, RES, SBFL, case_ids  # noqa: E402
from pddl_io import read_domain_full  # noqa: E402

# 部位的中文說明用：pre＝前提，add＝新增效果，del＝刪除效果
PART = {"pre": "precondition", "add": "add effect", "del": "delete effect"}
# 只有這些標籤的條目可以當規則的依據；「未命名」不在裡面，所以不影響排名
BASE_STATUS = frozenset({"已命名", "靜態"})  # 未命名／參數缺失／不確定／LLM剔除 不轉成約束
LLM_STATUS = BASE_STATUS | {"LLM命名"}
RULE5 = "(5) 刪除規則：學到動作後仍成立，Domain 卻刪除"
# (key, ontology 檔, 可用 status, 是否用規則 5)
METHODS = [("sbfl", None, None, None),
           ("base_r14", "ontology_base.json", BASE_STATUS, False),
           ("base", "ontology_base.json", BASE_STATUS, True)]
# 一般版和匿名版，各加三種 LLM 方法
for _sfx in ("", "_anon"):
    METHODS += [(f"llmA{_sfx}", f"ontology_llmA{_sfx}.json", LLM_STATUS, True),
                (f"llmB{_sfx}", f"ontology_llmB{_sfx}.json", BASE_STATUS, True),
                (f"llmAB{_sfx}", f"ontology_llmAB{_sfx}.json", LLM_STATUS, True)]


# 把 "(at ?truck ?loc-from)" 轉成 ("at", (0, 1))，參數用位置表示，方便比對
def parse_literal(text, params):
    t = text.strip().lower()
    toks = re.findall(r"[^\s()]+", t)
    if toks and toks[0] == "not":
        toks = toks[1:]
    idx = {p: i for i, p in enumerate(params)}
    return toks[0], tuple(idx[a] for a in toks[1:])


# 反過來，把位置換回參數名稱，給人看的
def fmt(lit, params):
    return "(" + " ".join([lit[0]] + [params[i] for i in lit[1]]) + ")"


# 讀 SBFL 的候選清單，每一列是一個嫌疑行。
def load_candidates(case, dom):
    rows = list(csv.DictReader(open(SBFL / case / "ranking_blind.csv", encoding="utf-8")))  # 第 1 階段：直接讀，不重算
    for r in rows:
        r["ochiai"] = float(r["ochiai"])
        a = r["action"].lower()
        ct = r["component_type"]
        # 空位（add_effect_slot）：代表「這個動作可能漏寫了一條新增效果」
        if ct == "add_effect_slot":
            r["_part"], r["_lit"] = "add_slot", None
        else:
            r["_part"] = {"precondition_positive": "pre", "add_effect": "add", "delete_effect": "del"}[ct]
            r["_lit"] = parse_literal(r["literal"], dom[a]["params"])
        r["_action"] = a
    return rows


# 把草稿轉成約束清單。一條約束＝某個動作的某個部位「應該要有」某一條。
def constraints(onto, statuses):
    out = []
    for a, act in onto["actions"].items():
        for part, key in (("pre", "requires"), ("add", "adds"), ("del", "deletes")):
            seen = set()
            for e in act[key]:
                # 未命名、被剔除等標籤不能用 → 跳過
                if e["status"] not in statuses:
                    continue
                lit = (e["predicate"], tuple(e["alternatives_idx"][0]))
                # 相同的約束不重複列
                if (lit, part) in seen:
                    continue
                seen.add((lit, part))
                out.append({"action": a, "part": part, "lit": lit, "plans": set(e["support_plans"]),
                            "source": e["source"], "status": e["status"]})
    return out


# 找出「動作做完之後應該還成立」的事實，給規則 5 用。
# 例：drive-truck 需要 in-city，又沒有刪除它 → 開完車之後 in-city 應該還成立。
def persists(onto, a, statuses):
    """學到的「動作後仍成立」事實：需要且未被刪除。"""
    act = onto["actions"].get(a)
    if not act:
        return []
    dels = {(e["predicate"], tuple(e["alternatives_idx"][0])) for e in act["deletes"]
            if e["status"] in statuses}
    res = []
    for e in act["requires"]:
        if e["status"] not in statuses:
            continue
        lit = (e["predicate"], tuple(e["alternatives_idx"][0]))
        if lit not in dels:
            res.append((lit, set(e["support_plans"]), e["source"], e["status"]))
    return res


# 【規則 1～5 的實作】回傳：每個嫌疑行得到哪些計畫支持（用來算分），以及每條判斷的紀錄。
def reason(rows, onto, dom, with_delete_rule, statuses=BASE_STATUS):
    # 先把候選依（動作, 部位）分組
    by_part = defaultdict(list)
    slot = {}
    for r in rows:
        if r["_part"] == "add_slot":
            slot[r["_action"]] = r["assertion_id"]
        else:
            by_part[(r["_action"], r["_part"])].append(r)
    # 每個候選得到哪些計畫支持；支持的計畫數就是它的 Ontology 分數
    plans = defaultdict(set)
    log = []
    # ── 規則 1～4：逐條檢查草稿的約束 ──
    for c in constraints(onto, statuses):
        a, part, lit = c["action"], c["part"], c["lit"]
        params = dom[a]["params"] if a in dom else []
        rec = {"action": a, "part": PART[part], "constraint": fmt(lit, params) if params else str(lit),
               "source": c["source"], "status": c["status"], "support_plans": sorted(c["plans"])}
        cands = by_part.get((a, part), [])
        # 規則 1：錯誤 Domain 也有這一條 → 沒問題，不加分
        if any(r["_lit"] == lit for r in cands):
            rec.update(rule="(1) 滿足", target=None)
        else:
            # 找不到 → 看有沒有「參數相同、predicate 不同」的行
            same_args = [r for r in cands if r["_lit"][1] == lit[1] and r["_lit"][0] != lit[0]]
            # 規則 2（疑似替換）：剛好一行 → 可能是被換掉的，那一行加分
            # 例：草稿要 (airport ?loc)，錯誤 Domain 寫 (location ?loc) → (location ?loc) 加分
            #     草稿如果學錯，正確的行就會在這裡被冤枉
            if len(same_args) == 1:
                t = same_args[0]["assertion_id"]
                plans[t] |= c["plans"]
                rec.update(rule="(2) 疑似替換", target=t, target_literal=same_args[0]["literal"])
            # 規則 4：有好幾行都可能 → 分不出是哪一行，不加分
            elif len(same_args) > 1:
                rec.update(rule="(4) 多條可能對應，不加分", target=None,
                           ambiguous=[r["assertion_id"] for r in same_args])
            # 規則 3：少了一條新增效果 → 這個動作的空位加分
            elif part == "add" and a in slot:
                plans[slot[a]] |= c["plans"]
                rec.update(rule="(3) 找不到對應的 add → add effect 空位", target=slot[a])
            else:
                rec.update(rule="找不到對應，但非 add，不加分", target=None)
        log.append(rec)
    # ── 規則 5（刪除規則）──
    # 草稿認為動作後應該還成立的事實，錯誤 Domain 卻刪掉它 → 那條刪除效果加分
    # 例：草稿說 drive-truck 之後 in-city 還成立，錯誤 Domain 卻有 (not (in-city ...)) → 加分
    #     LLM-B 如果把草稿的 in-city 剔除，這個線索就沒了（H32、H33 變差的原因）
    if with_delete_rule:
        for a in {r["_action"] for r in rows}:
            for lit, ps, src, status in persists(onto, a, statuses):
                for r in by_part.get((a, "del"), []):
                    if r["_lit"] == lit:
                        plans[r["assertion_id"]] |= ps
                        log.append({"action": a, "part": "delete effect",
                                    "constraint": f"{fmt(lit, dom[a]['params'])} 動作後仍成立",
                                    "source": src, "status": status, "support_plans": sorted(ps),
                                    "rule": RULE5, "target": r["assertion_id"]})
    return {k: sorted(v) for k, v in plans.items()}, log


# 依 Ontology 分數重排，並算出每一行的名次區間。
def rerank(rows, onto_plans):
    """只重排最高分同分群組；回傳 [(row, onto_score, best, worst)]。"""
    # 找出 SBFL 最高分的同分群組，只重排這一群
    top = max(r["ochiai"] for r in rows)
    group = [r for r in rows if math.isclose(r["ochiai"], top)]
    rest = [r for r in rows if not math.isclose(r["ochiai"], top)]
    # Ontology 分數＝支持它的計畫數
    score = {r["assertion_id"]: len(onto_plans.get(r["assertion_id"], [])) for r in rows}
    group.sort(key=lambda r: -score[r["assertion_id"]])  # stable：同分維持原順序
    out = []
    pos = 0
    i = 0
    # 分數相同的算同一組，共用名次區間（最好名次～最差名次）
    while i < len(group):
        j = i
        while j < len(group) and score[group[j]["assertion_id"]] == score[group[i]["assertion_id"]]:
            j += 1
        for r in group[i:j]:
            out.append((r, score[r["assertion_id"]], pos + 1, pos + (j - i)))
        pos += j - i
        i = j
    # 群組外的維持 SBFL 原本的名次
    for r in rest:
        out.append((r, score[r["assertion_id"]], int(r["best_rank"]), int(r["worst_rank"])))
    return out, len(group)


# 把排名存成 CSV；reasons 欄寫出加分的理由。
def write_ranking(path, ranked, onto_plans, log):
    reasons = defaultdict(list)
    for rec in log:
        if rec.get("target"):
            tag = "【LLM命名】" if rec.get("status") == "LLM命名" else ""
            reasons[rec["target"]].append(f"{tag}{rec['rule']}｜{rec['part']} {rec['constraint']}｜計畫 {','.join(rec['support_plans'])}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["assertion_id", "action", "component_type", "literal", "ochiai", "ontology_score",
                    "support_plans", "best_rank", "worst_rank", "expected_rank", "reasons"])
        for r, sc, b, wr in ranked:
            aid = r["assertion_id"]
            w.writerow([aid, r["action"], r["component_type"], r["literal"], r["ochiai"], sc,
                        " ".join(onto_plans.get(aid, [])), b, wr, (b + wr) / 2, " ； ".join(reasons[aid])])


# 只執行檔案齊全的方法（例如沒跑匿名版就跳過匿名版）
def available_methods(cases):
    """ontology 檔在全部案例都存在的方法才執行。"""
    return [m for m in METHODS if m[1] is None or all((RES / c / m[1]).exists() for c in cases)]


# 30 案逐一重排，每種方法各排一次。
def main():
    cases = case_ids()
    methods = available_methods(cases)
    for case in cases:
        # 讀錯誤 Domain 和 SBFL 的候選清單
        _, dom = read_domain_full(DATA / case / "domain.pddl")
        rows = load_candidates(case, dom)
        out = {"case": case}
        for method, fname, statuses, delrule in methods:
            # 只用 SBFL 時沒有草稿，不加任何分數
            if method == "sbfl":
                plans, log = {}, []
            else:
                onto = json.loads((RES / case / fname).read_text(encoding="utf-8"))
                plans, log = reason(rows, onto, dom, delrule, statuses)
            ranked, gsize = rerank(rows, plans)
            write_ranking(RES / case / f"ranking_{method}.csv", ranked, plans, log)
            # 重排後，並列第一的有幾行
            new_top = sum(1 for _, _, b, _ in ranked if b == 1) and \
                max(wr for _, _, b, wr in ranked if b == 1)
            out[method] = {"ontology_file": fname, "rules": None if method == "sbfl" else ("1-5" if delrule else "1-4"),
                           "statuses": sorted(statuses) if statuses else None,
                           "sbfl_top_group_size": gsize, "reranked_top_group_size": new_top,
                           "ontology_plans": plans, "constraint_log": log}
        (RES / case / "reasoning.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (RES / "methods.json").write_text(json.dumps([m[0] for m in methods], ensure_ascii=False), encoding="utf-8")
    print("reranked", len(cases), "cases; methods:", ", ".join(m[0] for m in methods))


if __name__ == "__main__":
    main()
