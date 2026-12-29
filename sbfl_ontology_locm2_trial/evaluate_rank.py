# 【這支程式在做什麼】對答案：LOCM 草稿和 LOCM2 草稿，排出來的正解名次比一比。
# 排名全部存好（rank_frozen.json）之後才執行。正解直接讀之前評估存好的 summary.json（gold 欄），
# 這是這個資料夾唯一讀答案的程式。
# 注意：blocks、rovers 之前都看過結果，所以這只是「LOCM2 有沒有用」的小試，不是公平考試。
import csv
import hashlib
import json

import trial_paths as P

GOLD_FROM = {"blocks": P.ROOT / "sbfl_ontology_v5" / "results" / "summary.json",
             "rovers": P.ROOT / "sbfl_ontology_test_fi" / "results" / "summary.json"}


def main():
    for name, digest in json.loads((P.OUT / "rank_frozen.json").read_text(encoding="utf-8")).items():
        if hashlib.sha256((P.OUT / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"排名檔被改過：{name}")
    L = ["# LOCM2 草稿接上排名（v5，關掉唯一狀態）", "",
         "同一套排法，只換草稿。blocks、rovers 之前都看過結果，這只是小試，不是公平考試。", "",
         "| Domain（案數） | 期望名次：LOCM | 期望名次：LOCM2 | LOCM2 變好 | LOCM2 變差 | 一樣 |", "|---|---:|---:|---:|---:|---:|"]
    detail = []
    for d in P.DATA:
        gold = {c["case"]: c["gold"] for c in json.loads(GOLD_FROM[d].read_text(encoding="utf-8"))["per_case"]
                if c["domain"] == d}
        rows = []
        for case in sorted(gold):
            def exp(tag):
                f = P.OUT / d / case / f"ranking_v5_{tag}.csv"
                return next(float(r["expected_rank"]) for r in csv.DictReader(open(f, encoding="utf-8"))
                            if r["assertion_id"] == gold[case])
            a, b = exp("locm"), exp("locm2")
            rows.append((case, a, b))
            detail.append({"domain": d, "case": case, "gold": gold[case], "locm": a, "locm2": b})
        n = len(rows)
        L.append(f"| {d}（{n}） | {sum(a for _, a, _ in rows) / n:.2f} | {sum(b for _, _, b in rows) / n:.2f} | "
                 f"{sum(b < a for _, a, b in rows)} | {sum(b > a for _, a, b in rows)} | {sum(b == a for _, a, b in rows)} |")
    L += ["", "## 名次有變的案例", "", "| 案例 | 正解 | LOCM | LOCM2 |", "|---|---|---:|---:|"]
    L += [f"| {x['case']} | {x['gold']} | {x['locm']} | {x['locm2']} |" for x in detail if x["locm"] != x["locm2"]]
    (P.OUT / "rank_detail.json").write_text(json.dumps(detail, ensure_ascii=False, indent=1), encoding="utf-8")
    (P.OUT / "rank_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
