# 【這支程式在做什麼】對答案、算成績、寫報告。所有排名都算完之後才執行，
# 是這個資料夾唯一讀正確答案的程式。指標的算法直接用原本 evaluate.py 的。
import csv
import hashlib

import hier_paths as P
from evaluate import TYPE, agg, gold_candidate  # 原本的程式：找正解、算指標

LABEL = {"sbfl": "SBFL-only", "base": "規則 1～5",
         "locm_base": "現在最好的（規則 1～5＋LOCM 規則）",
         "locm_base_clean": "現在最好的＋改動二（刪拿掉又加回）",
         "locm_hier_base": "現在最好的＋改動一（階層）",
         "locm_hier_base_clean": "現在最好的＋兩個改動"}
NOW, FINAL = "locm_base", "locm_hier_base_clean"


def main():
    # 1. 確認排名在對答案之前就固定了
    for name, digest in P.read_json(P.OUT / "frozen.json").items():
        if hashlib.sha256((P.OUT / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"排名檔被改過：{name}")
    # 2. 對答案
    cases = []
    for m in P.read_json(P.DATA / "evaluation/case_manifest.json"):
        case = m["case_id"]
        typ = "替換" if m["original_assertion"] and m["replacement_assertion"] else (
            "純刪除" if m["original_assertion"] else "純新增")
        rec = {"case": case, "type": TYPE[typ]}
        for method in LABEL:
            rows = list(csv.DictReader(open(P.OUT / case / f"ranking_{method}.csv", encoding="utf-8")))
            gold = rec.setdefault("gold", gold_candidate(m, rows))
            g = next((r for r in rows if r["assertion_id"] == gold), None)
            rec[method] = {"in_candidates": g is not None,
                           "best": int(g["best_rank"]) if g else None, "worst": int(g["worst_rank"]) if g else None,
                           "expected": float(g["expected_rank"]) if g else None,
                           "top_group_size": max(int(r["worst_rank"]) for r in rows if r["best_rank"] == "1"),
                           "in_top_group": bool(g) and g["best_rank"] == "1"}
        rec["flagged"] = P.read_json(P.OUT / case / "violations.json")
        rec["removed"] = P.read_json(P.OUT / case / "cleaned.json")
        cases.append(rec)
    # 3. 算成績
    groups = {"全部": cases, **{t: [c for c in cases if c["type"] == t] for t in ("新增", "刪除", "替換")}}
    summary = {g: {m: agg(cs, m) for m in LABEL} for g, cs in groups.items()}
    # 4. 確認「規則 1～5」和「現在最好的」和之前算的一樣
    old = P.read_json(P.LOCM_RES / "summary.json")["summary"]["全部"]
    for m in ("sbfl", "base", "locm_base"):
        if old[m] != summary["全部"][m]:
            raise SystemExit(f"{m} 和之前的成績不同：{old[m]} / {summary['全部'][m]}")
    # 規則「階層」標了幾行、標對幾行
    hit = [(c, v) for c in cases for v in c["flagged"] if "階層" in v["rules"]]
    only = [(c, v) for c, v in hit if len(v["rules"]) == 1]
    hier = {"cases": len({c["case"] for c, _ in hit}), "lines": len(hit),
            "correct": sum(v["assertion_id"] == c["gold"] for c, v in hit),
            "new_lines": len(only), "new_correct": sum(v["assertion_id"] == c["gold"] for c, v in only)}

    def diff(m):
        d = {c["case"]: c[m]["expected"] - c[NOW]["expected"] for c in cases}
        return [k for k, x in d.items() if x < 0], [k for k, x in d.items() if x > 0]
    P.write_json(P.OUT / "summary.json", {"summary": summary, "hier_rule": hier, "per_case": cases,
                                          "vs_now": {m: diff(m) for m in LABEL}})

    # 5. 報告
    top = lambda s, k: "/".join(str(s[f"{k}_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    names = lambda cs: "、".join(cs) or "無"  # noqa: E731
    L = ["# 兩個改動的結果", "",
         "改動一：類別上下層（階層）＋規則「階層」。改動二：刪掉草稿裡「拿掉又加回」的條件。",
         "兩個改動都在對答案之前定好，對答案之後沒有再改。", "",
         "## 主表（30 案）", "",
         "| 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 期望名次 | 最前群組大小 | 正解在最前群組 |",
         "|---|---|---|---:|---:|---:|"]
    for m in LABEL:
        s = summary["全部"][m]
        L.append(f"| {LABEL[m]} | {top(s, 'strict')} | {top(s, 'tie')} | {s['mean_expected_rank']:.2f} | "
                 f"{s['mean_top_group_size']:.2f} | {s['gold_in_top_group']} |")
    L += ["", "## 和「現在最好的」逐案比", "", "| 方法 | 變好 | 變差 |", "|---|---|---|"]
    for m in ("locm_base_clean", "locm_hier_base", FINAL):
        b, w = diff(m)
        L.append(f"| {LABEL[m]} | {len(b)} 案（{names(b)}） | {len(w)} 案（{names(w)}） |")
    L += ["", "## 依錯誤類型（Strict Top-1/3/5，逗號後是期望名次）", "",
          "| 錯誤類型（案數） | " + " | ".join(LABEL[m] for m in (NOW, FINAL)) + " |", "|---|---|---|"]
    L += [f"| {t}（{len(groups[t])}） | " + " | ".join(
        f"{top(summary[t][m], 'strict')}，{summary[t][m]['mean_expected_rank']:.2f}" for m in (NOW, FINAL)) + " |"
        for t in ("新增", "刪除", "替換")]
    rm = [c for c in cases if c["removed"]]
    L += ["", "## 改動二刪了什麼", "",
          f"30 案中有 {len(rm)} 案刪了條件，共刪 {sum(len(c['removed']) for c in cases)} 對「拿掉又加回」。", ""]
    L += [f"- {c['case']}：" + "、".join(f"{x['action']} {x['literal']}" for x in c["removed"]) for c in rm[:5]]
    if len(rm) > 5:
        L.append(f"- ……其他 {len(rm) - 5} 案類似")
    L += ["", "## 規則「階層」標得準不準", "",
          f"標了 {hier['cases']} 案、{hier['lines']} 行，其中 {hier['correct']} 行是正解。",
          f"LOCM 規則沒標到、只有「階層」標到的：{hier['new_lines']} 行，其中 {hier['new_correct']} 行是正解。", "",
          "| 案例 | 正解 | 「階層」標到的行 | 理由 | 現在最好的名次 | 兩個改動後的名次 |", "|---|---|---|---|---|---|"]
    for c, v in hit:
        L.append(f"| {c['case']} | {c['gold']} | {v['assertion_id']} | {v['rules']['階層']} | "
                 f"{c[NOW]['best']}～{c[NOW]['worst']} | {c[FINAL]['best']}～{c[FINAL]['worst']} |")
    L += ["", "## 學到的階層（H51）", ""] + P.read_json(P.OUT / "H51" / "hierarchy.json")["describe"]
    (P.OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
