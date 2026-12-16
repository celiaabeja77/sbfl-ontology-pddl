"""評估：所有排名（rerank.py）算完後才執行。本資料夾只有這個檔讀 case_manifest.json 與 reference/domain.pddl。

輸出：results/summary.json、summary_by_method.csv、per_case.csv、results/Hxx/eval.json
"""
# 【這支程式在做什麼】對答案、算成績。所有排名都算完之後才執行，是唯一會讀正確答案的程式。
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paths import CACHE, DATA, RES, SBFL  # noqa: E402
from pddl_io import read_domain_full  # noqa: E402
from onto_quality import eval_A, eval_drop, eval_naming  # noqa: E402

# 方法代號 → 報表上顯示的名稱
LABEL = {"sbfl": "SBFL-only", "base_r14": "規則1～4（非LLM，舊 plan）", "base": "規則1～5（非LLM，舊 plan_del）",
         "llmA": "規則1～5＋LLM命名", "llmB": "規則1～5＋LLM剔除靜態", "llmAB": "規則1～5＋LLM命名＋剔除"}
for _k in ("llmA", "llmB", "llmAB"):
    LABEL[_k + "_anon"] = LABEL[_k] + "（匿名）"
# 各版本草稿的檔名
ONTO_FILE = {"base": "ontology_base.json"}
for _k in ("llmA", "llmB", "llmAB"):
    ONTO_FILE[_k] = f"ontology_{_k}.json"
    ONTO_FILE[_k + "_anon"] = f"ontology_{_k}_anon.json"
# 錯誤類型的名稱
TYPE = {"替換": "替換", "純刪除": "刪除", "純新增": "新增"}
# 統計的分組名稱（目前程式沒有用到，實際分組寫在 main 裡）
GROUPS = ("全部 30 案", "錯誤在候選集中", "新增", "刪除", "替換")


# 統一格式再比對（去括號、轉小寫）
def norm(lit):
    return " ".join(re.findall(r"[^\s()]+", (lit or "").lower()))


# 找出正確答案（被注入錯誤的那一行）是候選清單裡的哪一個。
# 純刪除的案例沒有「寫錯的行」，所以對應到那個動作的空位。
def gold_candidate(m, rows):
    a = m["faulty_action"].upper()
    if m["replacement_assertion"] is None:  # 純刪除：本資料集三案都刪 add effect → 對應 add effect 空位
        return f"{a}.add_effect_slot"
    target = norm(m["replacement_assertion"])
    sec = ".precondition[" if m["component"] == ":precondition" else ".effect["
    hits = [r["assertion_id"] for r in rows if r["action"].upper() == a and sec in r["assertion_id"]
            and norm(r["literal"]) == target]
    return hits[0] if len(hits) == 1 else None


# 計算一種方法的總成績：
#   strict_topK         Strict：同分時算最差名次，排進前 K 名的案例數
#   tie_topK            Tie-aware：同分時算最好名次，排進前 K 名的案例數
#   mean_expected_rank  期望名次：最好和最差名次的平均，再對所有案例取平均
#   mean_top_group_size 並列第一平均有幾行
#   gold_in_top_group   正解在並列第一那一群裡的案例數
def agg(cases, method):
    cs = [c for c in cases if c[method]["in_candidates"]]
    n = len(cases)
    r = {"n_cases": n, "n_in_candidates": len(cs)}
    for k in (1, 3, 5):
        r[f"strict_top{k}"] = sum(c[method]["worst"] <= k for c in cs)
        r[f"tie_top{k}"] = sum(c[method]["best"] <= k for c in cs)
    r["mean_expected_rank"] = sum(c[method]["expected"] for c in cs) / len(cs) if cs else None
    r["mean_top_group_size"] = sum(c[method]["top_group_size"] for c in cases) / n if n else None
    r["gold_in_top_group"] = sum(c[method]["in_top_group"] for c in cases)
    return r


# 比較兩種方法，找出是哪些判斷造成分數改變（報告的「變好、變差原因」從這裡來）。
def change_reasons(reasoning, method, ref, scores_m, scores_r, gold):
    """method 與 ref 的約束判定差異中，造成候選分數改變的條目（含 LLM 來源標記）。"""
    key = lambda r: (r["rule"], r.get("target"), r["part"], r["constraint"])  # noqa: E731
    lm = {key(r): r for r in reasoning[method]["constraint_log"] if r.get("target")}
    lr = {key(r): r for r in reasoning[ref]["constraint_log"] if r.get("target")}
    # 分數有變的候選
    moved = {t for t in set(scores_m) | set(scores_r) if scores_m.get(t, 0) != scores_r.get(t, 0)}
    out = []
    # 這個方法多出來的判斷
    for k in sorted(lm.keys() - lr.keys()):
        r = lm[k]
        if r["target"] in moved:
            out.append({"change": "新增約束", "target": r["target"], "is_gold": r["target"] == gold,
                        "rule": r["rule"], "constraint": f"{r['part']} {r['constraint']}",
                        "status": r.get("status"), "source": r.get("source")})
    # 這個方法少掉的判斷
    for k in sorted(lr.keys() - lm.keys()):
        r = lr[k]
        if r["target"] in moved:
            out.append({"change": "少了約束", "target": r["target"], "is_gold": r["target"] == gold,
                        "rule": r["rule"], "constraint": f"{r['part']} {r['constraint']}",
                        "status": r.get("status"), "source": r.get("source")})
    return out


# 統計 LLM 呼叫：次數、採用幾個、剔除幾條、失敗原因、花費時間。
def llm_stats(cases, sfx):
    logs = [json.loads((RES / c / f"llm_log{sfx}.json").read_text(encoding="utf-8"))
            for c in cases if (RES / c / f"llm_log{sfx}.json").exists()]
    if not logs:
        return None
    st = {"cases": len(logs), "model": logs[0]["model"], "A_calls": 0, "B_calls": 0, "A_adopted": 0,
          "A_no_predicate": 0, "A_rejected": 0, "A_reject_reasons": Counter(), "A_warnings": Counter(),
          "B_drops": 0, "B_conditions": 0, "B_not_mentioned": 0, "B_issues": Counter(), "parse_errors": 0,
          "from_cache": 0, "total_seconds": 0.0}
    # 逐案累加：先算 A（命名），再算 B（剔除）
    for lg in logs:
        for x in lg["A"]:
            st["A_calls"] += 1
            st["A_adopted"] += x["adopted"]
            st["A_no_predicate"] += x["decision"] == "no_predicate"
            st["A_rejected"] += x["decision"] == "rejected"
            st["A_reject_reasons"].update(x["validation"]["reasons"])
            st["A_warnings"].update(x["validation"]["warnings"])
            st["parse_errors"] += "無法解析 JSON" in x["validation"]["reasons"]
            st["from_cache"] += x["from_cache"]
            st["total_seconds"] += x["elapsed_seconds"] or 0
        for x in lg["B"]:
            st["B_calls"] += 1
            st["B_conditions"] += len(x["decisions"])
            st["B_drops"] += sum(d["adopted_drop"] for d in x["decisions"])
            st["B_not_mentioned"] += sum(not d["mentioned"] for d in x["decisions"])
            st["B_issues"].update(re.sub(r"：.*", "", i) for i in x["validation"]["issues"])
            st["parse_errors"] += "無法解析 JSON" in x["validation"]["issues"]
            st["from_cache"] += x["from_cache"]
            st["total_seconds"] += x["elapsed_seconds"] or 0
    st["calls"] = st["A_calls"] + st["B_calls"]
    st["total_seconds"] = round(st["total_seconds"], 1)
    for k in ("A_reject_reasons", "A_warnings", "B_issues"):
        st[k] = dict(st[k].most_common())
    st["cache_files_in_folder"] = len(list(CACHE.glob("*.json"))) if CACHE.exists() else 0
    return st


# 評估的主流程：逐案對答案 → 分組統計 → 草稿品質 → 輸出。
def main():
    methods = json.loads((RES / "methods.json").read_text(encoding="utf-8"))
    # 讀正確答案：每案錯在哪一行，以及正確的 Domain
    manifest = json.loads((DATA / "evaluation/case_manifest.json").read_text(encoding="utf-8"))
    _, correct = read_domain_full(DATA / "reference/domain.pddl")
    # dyn：會被動作改變的 predicate，其餘的就是靜態
    dyn = {l[0] for act in correct.values() for sec in ("add", "del") for l in act[sec]}
    versions = [v for v in ONTO_FILE if all((RES / m["case_id"] / ONTO_FILE[v]).exists() for m in manifest)]
    per_case, quality = [], {v: {} for v in versions}
    # ── 逐案評估 ──
    for m in manifest:
        case = m["case_id"]
        # 判斷錯誤類型：替換（改寫一條）／純刪除（少一條）／純新增（多一條）
        typ = "替換" if m["original_assertion"] and m["replacement_assertion"] else (
            "純刪除" if m["original_assertion"] else "純新增")
        reasoning = json.loads((RES / case / "reasoning.json").read_text(encoding="utf-8"))
        rec = {"case": case, "type": TYPE[typ],
               "fault": f"{m['faulty_action']} {m['component']}: {m['original_assertion']} -> {m['replacement_assertion']}"}
        gold = None
        scores = {}
        # 每種方法各看一次正解排第幾
        for method in methods:
            rows = list(csv.DictReader(open(RES / case / f"ranking_{method}.csv", encoding="utf-8")))
            # 找出正解是哪一行，並確認和 SBFL 階段的紀錄一致
            if gold is None:
                gold = gold_candidate(m, rows)
                sbfl_gold = json.loads((SBFL / case / "summary.json").read_text(encoding="utf-8"))["ground_truth_assertion"]
                rec["gold"] = gold
                rec["gold_matches_sbfl_summary"] = gold == sbfl_gold
            scores[method] = {r["assertion_id"]: int(r["ontology_score"]) for r in rows}
            # g＝正解的排名資料；top＝並列第一的所有候選
            g = next((r for r in rows if r["assertion_id"] == gold), None)
            top = [r for r in rows if int(r["best_rank"]) == 1]
            rec[method] = {
                "in_candidates": g is not None,
                "best": int(g["best_rank"]) if g else None,
                "worst": int(g["worst_rank"]) if g else None,
                "expected": float(g["expected_rank"]) if g else None,
                "onto_score": int(g["ontology_score"]) if g else None,
                "top_group_size": max(int(r["worst_rank"]) for r in top),
                "in_top_group": bool(g) and int(g["best_rank"]) == 1,
                "top_candidates": [r["assertion_id"] for r in top],
            }
        # 找出名次改變的原因：LLM 方法都和「不用 LLM 的規則 1～5」比
        rec["_reasons"] = {}
        for method in methods:
            ref = "sbfl" if method in ("base", "base_r14") else ("base" if method.startswith("llm") else None)
            if ref and ref in methods:
                rec["_reasons"][method] = change_reasons(reasoning, method, ref, scores[method], scores[ref], gold) \
                    if ref != "sbfl" else []
        per_case.append(rec)
        ev = {"case_result": {k: v for k, v in rec.items() if k != "_reasons"}, "ontology_quality": {}}
        base_onto = None
        # 評估每個版本的草稿：Precision／Recall、命名對錯、剔除對錯
        for v in versions:
            onto = json.loads((RES / case / ONTO_FILE[v]).read_text(encoding="utf-8"))
            if v == "base":
                base_onto = onto
            q = {"A": eval_A(onto, correct, dyn), "naming": eval_naming(onto, correct)}
            # 有剔除的版本（llmB、llmAB）才評估剔除
            if "B" in v and base_onto is not None:
                q["drop"] = eval_drop(base_onto, onto, correct)
            quality[v][case] = q
            ev["ontology_quality"][v] = q
        (RES / case / "eval.json").write_text(json.dumps(ev, ensure_ascii=False, indent=1), encoding="utf-8")

    # ── 分組統計：全部、依錯誤類型 ──
    groups = {"全部 30 案": per_case,
              "錯誤在候選集中": [c for c in per_case if c["sbfl"]["in_candidates"]],
              "新增": [c for c in per_case if c["type"] == "新增"],
              "刪除": [c for c in per_case if c["type"] == "刪除"],
              "替換": [c for c in per_case if c["type"] == "替換"]}
    summary = {g: {m: agg(cs, m) for m in methods} for g, cs in groups.items()}

    # 變好、變差：base 系列對 SBFL-only；LLM 方法對 base
    changes = {}
    for method in methods:
        if method == "sbfl":
            continue
        ref = "sbfl" if method.startswith("base") else "base"
        better, worse, detail = [], [], []
        for c in per_case:
            if not (c[method]["in_candidates"] and c[ref]["in_candidates"]):
                continue
            # 期望名次的差：大於 0 是變差，小於 0 是變好，等於 0 是沒變
            d = c[method]["expected"] - c[ref]["expected"]
            if d == 0:
                continue
            (worse if d > 0 else better).append(c["case"])
            detail.append({"case": c["case"], "type": c["type"], "gold": c["gold"],
                           "direction": "變差" if d > 0 else "變好",
                           "ref_interval": f"{c[ref]['best']}～{c[ref]['worst']}", "ref_expected": c[ref]["expected"],
                           "interval": f"{c[method]['best']}～{c[method]['worst']}", "expected": c[method]["expected"],
                           "gold_score_ref": c[ref]["onto_score"], "gold_score": c[method]["onto_score"],
                           "reasons": c["_reasons"].get(method, [])})
        changes[method] = {"reference": ref, "better": better, "worse": worse, "detail": detail}

    # Ontology 品質彙總
    qual_total = {}
    for v in versions:
        # 把 30 案的條數加總
        tot = {k: {"learned": 0, "tp": 0, "gold": 0, "gold_found": 0} for k in ("dynamic", "static", "all")}
        nm = Counter()
        conf = {}
        drop = Counter()
        drop_lists = {"wrong_drops": [], "right_drops": [], "kept_but_absent": []}
        for case, q in quality[v].items():
            for k in tot:
                for f in tot[k]:
                    tot[k][f] += q["A"][k][f]
            for f, val in q["naming"].items():
                if isinstance(val, int):
                    nm[f] += val
            for cf, (n, ok) in q["naming"]["llm_by_confidence"].items():
                conf.setdefault(cf, [0, 0])
                conf[cf][0] += n
                conf[cf][1] += ok
            if "drop" in q:
                for f in ("static", "static_absent_in_correct", "dropped", "dropped_absent_in_correct"):
                    drop[f] += q["drop"][f]
                for f in drop_lists:
                    drop_lists[f] += [f"{case} {x}" for x in q["drop"][f]]
        # 用加總後的條數算 Precision／Recall。
        # 注意：簡報和文件上的數字是「每案各算一次再平均」，和這裡的算法不同，數字會有一點差。
        for k, c in tot.items():
            c["precision"] = c["tp"] / c["learned"] if c["learned"] else None
            c["recall"] = c["gold_found"] / c["gold"] if c["gold"] else None
        entry = {"A": tot, "naming": dict(nm), "llm_naming_by_confidence": conf}
        # 剔除的成績：precision＝刪的裡面有幾成真的該刪，recall＝該刪的有幾成被刪掉
        if drop:
            d = dict(drop)
            d["drop_precision"] = d["dropped_absent_in_correct"] / d["dropped"] if d["dropped"] else None
            d["drop_recall"] = d["dropped_absent_in_correct"] / d["static_absent_in_correct"] \
                if d["static_absent_in_correct"] else None
            entry["drop"] = {**d, **drop_lists}
        qual_total[v] = entry

    cases = [m["case_id"] for m in manifest]
    # ── 輸出：summary.json（全部數字）──
    out = {"methods": methods, "labels": {m: LABEL[m] for m in methods}, "ontology_versions": versions,
           "summary": summary, "changes": changes,
           "per_case": [{k: v for k, v in c.items() if k != "_reasons"} for c in per_case],
           "ontology_quality_total": qual_total,
           "ontology_quality_per_case": {v: {c: {"A_all": q["A"]["all"],
                                                 "naming": {k: x for k, x in q["naming"].items() if k != "details"}}
                                             for c, q in quality[v].items()} for v in versions},
           "llm_stats": {"normal": llm_stats(cases, ""), "anonymized": llm_stats(cases, "_anon")},
           "llm_meta": next((json.loads((RES / cases[0] / ONTO_FILE[v]).read_text(encoding="utf-8"))["llm"]
                             for v in ("llmA", "llmA_anon") if v in versions), None),
           "gold_matches_sbfl_summary": all(c["gold_matches_sbfl_summary"] for c in per_case)}
    (RES / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # ── 輸出：summary_by_method.csv（每種方法的總成績）──
    with open(RES / "summary_by_method.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["群組", "方法", "案例數", "錯誤在候選集", "Strict Top-1", "Strict Top-3", "Strict Top-5",
                    "Tie Top-1", "Tie Top-3", "Tie Top-5", "平均期望名次", "最高分群組平均大小", "錯誤在最高分群組"])
        for g, d in summary.items():
            for m in methods:
                r = d[m]
                w.writerow([g, LABEL[m], r["n_cases"], r["n_in_candidates"], r["strict_top1"], r["strict_top3"],
                            r["strict_top5"], r["tie_top1"], r["tie_top3"], r["tie_top5"],
                            f"{r['mean_expected_rank']:.2f}", f"{r['mean_top_group_size']:.2f}", r["gold_in_top_group"]])
    # ── 輸出：per_case.csv（每案一列）──
    with open(RES / "per_case.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        hdr = ["案例", "錯誤類型", "改動", "評估候選"]
        for m in methods:
            hdr += [f"{LABEL[m]} 名次區間", f"{LABEL[m]} 期望名次", f"{LABEL[m]} Ontology 分數", f"{LABEL[m]} 最高分群組大小"]
        for v in versions:
            hdr += [f"Ontology[{v}] P", f"Ontology[{v}] R"]
        w.writerow(hdr)
        for c in per_case:
            row = [c["case"], c["type"], c["fault"], c["gold"]]
            for m in methods:
                x = c[m]
                row += [f"{x['best']}～{x['worst']}", x["expected"], x["onto_score"], x["top_group_size"]]
            for v in versions:
                a = quality[v][c["case"]]["A"]["all"]
                row += [f"{a['precision']:.3f}", f"{a['recall']:.3f}"]
            w.writerow(row)
    # 在畫面上印出主表
    for m in methods:
        r = summary["全部 30 案"][m]
        print(f"{LABEL[m]:28} Strict {r['strict_top1']}/{r['strict_top3']}/{r['strict_top5']}  "
              f"Tie {r['tie_top1']}/{r['tie_top3']}/{r['tie_top5']}  期望 {r['mean_expected_rank']:.2f}  "
              f"群組 {r['mean_top_group_size']:.2f}")
    print({k: (len(v["better"]), len(v["worse"])) for k, v in changes.items()})
    print("gold matches SBFL summary:", out["gold_matches_sbfl_summary"])


if __name__ == "__main__":
    main()
