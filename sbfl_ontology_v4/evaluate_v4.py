# 【這支程式在做什麼】對答案、寫報告。排名全部算完才執行，是這個資料夾唯一讀正確答案的程式。
import csv
import hashlib

import v4_paths as P
from evaluate import TYPE, agg, gold_candidate  # 原本的程式：找正解、算指標
from tools_json import read_json, write_json

LABEL = {"v3": "v3（上一版）", "v4": "v4（加「狀態」檢查）"}
NAME = {"logistics": "Logistics", "gripper": "Gripper", "ferry": "Ferry", "miconic": "Miconic",
        "blocks": "Blocksworld", "depot": "Depot"}


def record(folder, gold):
    rec = {}
    for m in LABEL:
        rows = list(csv.DictReader(open(folder / f"ranking_{m}.csv", encoding="utf-8")))
        g = next(r for r in rows if r["assertion_id"] == gold)
        rec[m] = {"in_candidates": True, "best": int(g["best_rank"]), "worst": int(g["worst_rank"]),
                  "expected": float(g["expected_rank"]),
                  "top_group_size": max(int(r["worst_rank"]) for r in rows if r["best_rank"] == "1"),
                  "in_top_group": g["best_rank"] == "1"}
    return rec


def main():
    for name, digest in read_json(P.OUT / "frozen.json").items():
        if hashlib.sha256((P.OUT / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"排名檔被改過：{name}")
    cases = []
    for m in read_json(P.LOG_DATA / "evaluation/case_manifest.json"):
        folder = P.OUT / "logistics" / m["case_id"]
        typ = "替換" if m["original_assertion"] and m["replacement_assertion"] else (
            "純刪除" if m["original_assertion"] else "純新增")
        rows = [{**r, "action": r["assertion_id"].split(".")[0]}
                for r in csv.DictReader(open(folder / "ranking_v3.csv", encoding="utf-8"))]
        gold = gold_candidate(m, rows)
        cases.append({"domain": "logistics", "case": m["case_id"], "type": TYPE[typ], "gold": gold,
                      "flags": read_json(folder / "flags.json"), **record(folder, gold)})
    for d in P.DOMAINS:
        for case, t in read_json(P.OTHER / "data" / d / "truth.json").items():
            folder = P.OUT / d / case
            cases.append({"domain": d, "case": case, "type": t["type"], "gold": t["gold"],
                          "flags": read_json(folder / "flags.json"), **record(folder, t["gold"])})
    groups = {d: [c for c in cases if c["domain"] == d] for d in ["logistics", *P.DOMAINS]}
    groups["其他 5 個合計"] = [c for c in cases if c["domain"] != "logistics"]
    summary = {g: {m: agg(cs, m) for m in LABEL} for g, cs in groups.items()}
    # v3 重排的結果要和 v3 算的一模一樣
    old = read_json(P.V3 / "results/summary.json")["summary"]
    for g in ("logistics", "其他 5 個合計"):
        if old[g]["all"] != summary[g]["v3"]:
            raise SystemExit(f"{g} 的 v3 結果和之前不同")
    hit = [(c, v) for c in cases for v in c["flags"] if "狀態" in v["rules"]]
    write_json(P.OUT / "summary.json", {"summary": summary, "per_case": cases})

    top = lambda s: "/".join(str(s[f"strict_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    L = ["# 加「狀態」檢查的結果", "",
         "種類不同的格子用型別檢查（類別、階層），種類一樣的格子看每一格在動作前後的狀態（新的「狀態」檢查）。",
         "規則在對答案之前定好，對完沒有再改。", "",
         "| Domain（案數） | 方法 | Strict Top-1/3/5 | 期望名次 | 最前群組大小 | 正解在最前群組 |", "|---|---|---|---:|---:|---:|"]
    for g, cs in groups.items():
        for m in LABEL:
            s = summary[g][m]
            L.append(f"| {NAME.get(g, g)}（{len(cs)}） | {LABEL[m]} | {top(s)} | {s['mean_expected_rank']:.2f} | "
                     f"{s['mean_top_group_size']:.2f} | {s['gold_in_top_group']} |")
    L += ["", f"## 「狀態」檢查標了 {len(hit)} 行，其中 {sum(v['assertion_id'] == c['gold'] for c, v in hit)} 行是正解", "",
          "| 案例 | 標到的行 | 是正解嗎 | 理由 | v3 名次 | v4 名次 |", "|---|---|---|---|---|---|"]
    for c, v in hit:
        L.append(f"| {c['case']} | {v['assertion_id']} {v['literal']} | {'是' if v['assertion_id'] == c['gold'] else '否'} | "
                 f"{v['rules']['狀態']} | {c['v3']['best']}～{c['v3']['worst']} | {c['v4']['best']}～{c['v4']['worst']} |")
    (P.OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
