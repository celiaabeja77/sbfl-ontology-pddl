# 【這支程式在做什麼】對答案、算成績、寫報告 results/report.md。
# 所有排名都算完之後才執行，是這個資料夾唯一讀 truth.json 排成績的程式。指標用原本的算法。
import csv
import hashlib

from tools import DATA, DOMAINS, RES, read_json, write_json
from evaluate import agg  # 原本的程式：算指標

LABEL = {"sbfl": "SBFL-only", "base": "規則 1～5", "locm": "LOCM 規則", "locm_base": "規則 1～5＋LOCM 規則",
         "nosbfl_locm_base": "規則 1～5＋LOCM 規則（不用 SBFL）"}
NAME = {"gripper": "Gripper", "ferry": "Ferry", "miconic": "Miconic", "blocks": "Blocksworld", "depot": "Depot"}
RULES = ["類別", "唯一狀態"]


def main():
    # 確認排名沒有被改過
    for name, digest in read_json(RES / "frozen.json").items():
        if hashlib.sha256((RES / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"排名檔被改過：{name}")
    cases = []
    for d in DOMAINS:
        for case, t in read_json(DATA / d / "truth.json").items():
            rec = {"domain": d, "case": case, "type": t["type"], "gold": t["gold"],
                   "flagged": read_json(RES / d / case / "violations.json"),
                   **read_json(RES / d / case / "checked_sorts.json")}
            for m in LABEL:
                rows = list(csv.DictReader(open(RES / d / case / f"ranking_{m}.csv", encoding="utf-8")))
                g = next(r for r in rows if r["assertion_id"] == t["gold"])
                best, worst = int(g["best_rank"]), int(g["worst_rank"])
                rec[m] = {"in_candidates": True, "best": best, "worst": worst, "expected": (best + worst) / 2,
                          "top_group_size": max(int(r["worst_rank"]) for r in rows if r["best_rank"] == "1"),
                          "in_top_group": best == 1}
            cases.append(rec)
    by = {d: [c for c in cases if c["domain"] == d] for d in DOMAINS}
    summary = {d: {m: agg(cs, m) for m in LABEL} for d, cs in {**by, "全部": cases}.items()}
    write_json(RES / "summary.json", {"summary": summary, "per_case": cases})

    top = lambda s, k: "/".join(str(s[f"{k}_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    L = ["# 換其他 domain 的結果", "", "方法完全沒改，案例由程式隨機產生。", "",
         "| Domain（案數） | 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 期望名次 | 最前群組大小 | 正解在最前群組 |",
         "|---|---|---|---|---:|---:|---:|"]
    for d, cs in {**by, "全部": cases}.items():
        for m in LABEL:
            s = summary[d][m]
            L.append(f"| {NAME.get(d, d)}（{len(cs)}） | {LABEL[m]} | {top(s, 'strict')} | {top(s, 'tie')} | "
                     f"{s['mean_expected_rank']:.2f} | {s['mean_top_group_size']:.2f} | {s['gold_in_top_group']} |")
    L += ["", "## 逐案比較（期望名次變小＝變好）", "",
          "| Domain | SBFL → 規則 1～5（變好／變差／一樣） | 規則 1～5 → 加 LOCM 規則（變好／變差／一樣） |", "|---|---|---|"]
    for d, cs in {**by, "全部": cases}.items():
        cell = []
        for a, b in (("sbfl", "base"), ("base", "locm_base")):
            diff = [c[b]["expected"] - c[a]["expected"] for c in cs]
            cell.append(f"{sum(x < 0 for x in diff)}／{sum(x > 0 for x in diff)}／{sum(x == 0 for x in diff)}")
        L.append(f"| {NAME.get(d, d)} | " + " | ".join(cell) + " |")
    L += ["", "## LOCM 規則標得準不準", "",
          "| Domain | 平均可檢查的類別 | 有標的案數 | 其中標到正解 | " + " | ".join(f"{r}（標對／標了）" for r in RULES) + " |",
          "|---|---|---:|---:|---|---|"]
    for d, cs in {**by, "全部": cases}.items():
        f = [c for c in cs if c["flagged"]]
        hit = sum(any(v["assertion_id"] == c["gold"] for v in c["flagged"]) for c in f)
        cell = []
        for r in RULES:
            x = [(c, v) for c in cs for v in c["flagged"] if r in v["rules"]]
            cell.append(f"{sum(v['assertion_id'] == c['gold'] for c, v in x)}／{len(x)}")
        n = len(cs)
        L.append(f"| {NAME.get(d, d)} | {sum(c['checked'] for c in cs) / n:.1f}／{sum(c['all'] for c in cs) / n:.1f} | {len(f)} | {hit} | " + " | ".join(cell) + " |")
    L += ["", "## 依錯誤類型（期望名次）", "", "| 類型（案數） | " + " | ".join(LABEL.values()) + " |", "|---|" + "---:|" * len(LABEL)]
    for t in ("新增", "刪除", "替換"):
        cs = [c for c in cases if c["type"] == t]
        L.append(f"| {t}（{len(cs)}） | " + " | ".join(f"{agg(cs, m)['mean_expected_rank']:.2f}" if cs else "－" for m in LABEL) + " |")
    (RES / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
