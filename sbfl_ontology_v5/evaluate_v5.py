# 【這支程式在做什麼】對答案、寫報告。排名全部算完才執行，是這個資料夾唯一讀正確答案的程式。
import csv
import hashlib

import v5_paths as P
from evaluate import TYPE, agg, gold_candidate  # 原本的程式：找正解、算指標
from tools_json import read_json, write_json

LABEL = {"v4": "v4（上一版）", "v5_no_unique": "v4＋關掉唯一狀態", "v5_fix_static": "v4＋改動到固定的事",
         "v5": "v5（兩個都改）"}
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
                for r in csv.DictReader(open(folder / "ranking_v4.csv", encoding="utf-8"))]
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
    # v4 重排的結果要和 v4 算的一模一樣
    old = read_json(P.P4.HERE / "results/summary.json")["summary"]
    for g in groups:
        if old[g]["v4"] != summary[g]["v4"]:
            raise SystemExit(f"{g} 的 v4 結果和之前不同")

    def diff(cs, m):
        x = [c[m]["expected"] - c["v4"]["expected"] for c in cs]
        return f"{sum(v < 0 for v in x)}／{sum(v > 0 for v in x)}"
    # 動到固定的事：改之前、改之後各標了幾行、標對幾行
    before = [(c, v) for c in cases for v in c["flags"] if "動到固定的事" in v["rules"]]
    after = [(c, v) for c, v in before if v["改過的動到固定的事"]]
    uniq = [(c, v) for c in cases for v in c["flags"] if "唯一狀態" in v["rules"]]
    ok = lambda xs: sum(v["assertion_id"] == c["gold"] for c, v in xs)  # noqa: E731
    write_json(P.OUT / "summary.json", {"summary": summary, "per_case": cases})

    top = lambda s: "/".join(str(s[f"strict_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    L = ["# v5 的結果", "",
         "改一：關掉「唯一狀態」。改二：「動到固定的事」遇到後面不帶東西的詞就跳過。",
         "兩個改動都是看過其他 domain 的結果才決定的，所以這 86 案已經不是公平的測試。", "",
         "## 期望名次（變好／變差是和 v4 逐案比）", "",
         "| Domain（案數） | " + " | ".join(LABEL.values()) + " |", "|---|" + "---|" * len(LABEL)]
    for g, cs in groups.items():
        L.append(f"| {NAME.get(g, g)}（{len(cs)}） | " + " | ".join(
            f"{summary[g][m]['mean_expected_rank']:.2f}" + ("" if m == "v4" else f"（{diff(cs, m)}）") for m in LABEL) + " |")
    L += ["", "## Strict Top-1/3/5", "", "| Domain | " + " | ".join(LABEL.values()) + " |", "|---|" + "---|" * len(LABEL)]
    for g in groups:
        L.append(f"| {NAME.get(g, g)} | " + " | ".join(top(summary[g][m]) for m in LABEL) + " |")
    L += ["", "## 兩條規則標得準不準（標對／標了）", "",
          f"- 唯一狀態（v5 關掉）：{ok(uniq)}／{len(uniq)}",
          f"- 動到固定的事：改之前 {ok(before)}／{len(before)}，改之後 {ok(after)}／{len(after)}"]
    (P.OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
