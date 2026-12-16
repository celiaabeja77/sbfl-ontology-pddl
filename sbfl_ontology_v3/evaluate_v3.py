# 【這支程式在做什麼】對答案、寫報告。所有排名都算完之後才執行，是唯一讀正確答案的程式。
import csv
import hashlib

import v3_paths as P
from evaluate import TYPE, agg, gold_candidate  # 原本的程式：找正解、算指標
from tools_json import read_json, write_json

LABEL = {"sbfl": "SBFL-only", "base": "規則 1～5", "now": "LOCM 規則版",
         "prev": "上一版（階層＋刪拿掉又加回）", "step1": "上一版＋第 1 步", "step2": "上一版＋第 2 步",
         "all": "上一版＋第 1、2 步（這一版）"}
NAME = {"logistics": "Logistics", "gripper": "Gripper", "ferry": "Ferry", "miconic": "Miconic",
        "blocks": "Blocksworld", "depot": "Depot"}
NEW_RULES = ["拿掉又加回", "動到固定的事", "階層", "類別", "唯一狀態"]


def record(folder, gold, rows_of):
    rec = {}
    for m in LABEL:
        rows = rows_of(m)
        g = next((r for r in rows if r["assertion_id"] == gold), None)
        rec[m] = {"in_candidates": g is not None, "best": int(g["best_rank"]) if g else None,
                  "worst": int(g["worst_rank"]) if g else None, "expected": float(g["expected_rank"]) if g else None,
                  "top_group_size": max(int(r["worst_rank"]) for r in rows if r["best_rank"] == "1"),
                  "in_top_group": bool(g) and g["best_rank"] == "1"}
    return rec


def main():
    for name, digest in read_json(P.OUT / "frozen.json").items():
        if hashlib.sha256((P.OUT / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"排名檔被改過：{name}")
    cases = []
    load = lambda folder: (lambda m: list(csv.DictReader(open(folder / f"ranking_{m}.csv", encoding="utf-8"))))  # noqa: E731
    # Logistics 的正解
    for m in read_json(P.LOG_DATA / "evaluation/case_manifest.json"):
        folder = P.OUT / "logistics" / m["case_id"]
        typ = "替換" if m["original_assertion"] and m["replacement_assertion"] else (
            "純刪除" if m["original_assertion"] else "純新增")
        # 排名檔沒有「動作」欄，從編號取出（例：LOAD-TRUCK.effect[2] → LOAD-TRUCK）
        rows = [{**r, "action": r["assertion_id"].split(".")[0]} for r in load(folder)("sbfl")]
        gold = gold_candidate(m, rows)
        cases.append({"domain": "logistics", "case": m["case_id"], "type": TYPE[typ], "gold": gold,
                      "flags": read_json(folder / "flags.json"), **record(folder, gold, load(folder))})
    # 其他 domain 的正解
    for d in P.DOMAINS:
        for case, t in read_json(P.OTHER / "data" / d / "truth.json").items():
            folder = P.OUT / d / case
            cases.append({"domain": d, "case": case, "type": t["type"], "gold": t["gold"],
                          "flags": read_json(folder / "flags.json"), **record(folder, t["gold"], load(folder))})
    groups = {"logistics": [c for c in cases if c["domain"] == "logistics"]}
    groups |= {d: [c for c in cases if c["domain"] == d] for d in P.DOMAINS}
    groups["其他 5 個合計"] = [c for c in cases if c["domain"] != "logistics"]
    summary = {g: {m: agg(cs, m) for m in LABEL} for g, cs in groups.items()}
    # 確認舊方法的成績和之前算的一樣
    old_log = read_json(P.ROOT / "sbfl_ontology_hier/results/summary.json")["summary"]["全部"]
    for m, o in (("sbfl", "sbfl"), ("base", "base"), ("now", "locm_base"), ("prev", "locm_hier_base_clean")):
        if old_log[o] != summary["logistics"][m]:
            raise SystemExit(f"Logistics {m} 和之前不同")
    old_oth = read_json(P.OTHER / "results/summary.json")["summary"]["全部"]
    for m, o in (("sbfl", "sbfl"), ("base", "base"), ("now", "locm_base")):
        if old_oth[o] != summary["其他 5 個合計"][m]:
            raise SystemExit(f"其他 domain {m} 和之前不同：{old_oth[o]} / {summary['其他 5 個合計'][m]}")

    def diff(cs, a, b):
        x = [c[b]["expected"] - c[a]["expected"] for c in cs]
        return sum(v < 0 for v in x), sum(v > 0 for v in x), sum(v == 0 for v in x)
    rules = {}
    for g, cs in groups.items():
        rules[g] = {}
        for r in NEW_RULES:
            hit = [(c, v) for c in cs for v in c["flags"] if r in v["rules"]]
            rules[g][r] = (sum(v["assertion_id"] == c["gold"] for c, v in hit), len(hit))
    write_json(P.OUT / "summary.json", {"summary": summary, "rules": rules, "per_case": cases})

    top = lambda s, k: "/".join(str(s[f"{k}_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    L = ["# 照三步改的結果", "",
         "規則都在跑之前定好，跑完沒有再改。第 1、2 步是看過 Logistics 那 5 案才想到的，",
         "所以 Logistics 的結果不能算公平；其他 5 個 domain 的 86 案沒有拿來設計規則，是真正的測試。", ""]
    for g in ("logistics", "其他 5 個合計"):
        L += [f"## {NAME.get(g, g)}（{len(groups[g])} 案）", "",
              "| 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 期望名次 | 最前群組大小 | 正解在最前群組 |",
              "|---|---|---|---:|---:|---:|"]
        for m in LABEL:
            s = summary[g][m]
            L.append(f"| {LABEL[m]} | {top(s, 'strict')} | {top(s, 'tie')} | {s['mean_expected_rank']:.2f} | "
                     f"{s['mean_top_group_size']:.2f} | {s['gold_in_top_group']} |")
        L.append("")
    L += ["## 逐案比較：這一版 vs 上一版（變好／變差／一樣）", "", "| Domain | 第 1 步 | 第 2 步 | 兩步都做 |", "|---|---|---|---|"]
    for g, cs in groups.items():
        L.append(f"| {NAME.get(g, g)} | " + " | ".join("／".join(map(str, diff(cs, "prev", m))) for m in ("step1", "step2", "all")) + " |")
    L += ["", "## 每條檢查標得準不準（標對幾行／標了幾行）", "", "| Domain | " + " | ".join(NEW_RULES) + " |", "|---|" + "---|" * len(NEW_RULES)]
    for g in groups:
        L.append(f"| {NAME.get(g, g)} | " + " | ".join(f"{a}／{b}" for a, b in (rules[g][r] for r in NEW_RULES)) + " |")
    L += ["", "## 每個 domain 的期望名次", "", "| Domain（案數） | " + " | ".join(LABEL[m] for m in ("base", "now", "prev", "all")) + " |", "|---|---:|---:|---:|---:|"]
    for g, cs in groups.items():
        L.append(f"| {NAME.get(g, g)}（{len(cs)}） | " + " | ".join(f"{summary[g][m]['mean_expected_rank']:.2f}" for m in ("base", "now", "prev", "all")) + " |")
    (P.OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
