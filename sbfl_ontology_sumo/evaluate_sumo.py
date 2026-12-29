# 【這支程式在做什麼】對答案，寫出 results/report.md。
#
# 【不偷看答案】只有這支程式會讀正確答案（answers/），而且要在 rank_sumo.py 排完、鎖住之後才跑。
#   鎖住的意思：rank_sumo.py 排完時，把每個排名檔的指紋（sha256）存進 results/frozen*.json。
#   這裡先檢查指紋，排名檔只要被改過一個字，就停止，不對答案。
#
# 正確答案從之前的評估結果讀（兩個都是當時排名鎖住後才產生的）：
#   answers/summary_fault_injection.json：9 個新 domain 的 268 題
#   answers/summary_v5.json             ：Logistics 30 題
# 每一題只用到 "gold"（錯的那一行的編號）。
#
# 輸出的表格：
#   期望名次 ＝ (最好名次 ＋ 最差名次) / 2，越小越好
#   Strict Top-1/3/5 ＝ 最差名次在前 1／3／5 名的題數（同分時用最差的算，比較嚴格）
#   比 v5 好／差 ＝ 名次比 v5 好或差的題目
#   標對／標了 ＝ SUMO 的檢查標了幾行、其中幾行真的是錯的那一行
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict

import sumo_paths as P

# 每一題錯的那一行：(domain, 案例) → assertion_id
GOLD = {}
for c in json.loads((P.ANSWERS / "summary_fault_injection.json").read_text(encoding="utf-8"))["per_case"]:
    GOLD[c["domain"], c["case"]] = c["gold"]
for c in json.loads((P.ANSWERS / "summary_v5.json").read_text(encoding="utf-8"))["per_case"]:
    if c["domain"] == "logistics":
        GOLD["logistics", c["case"]] = c["gold"]


def check_frozen(name):
    """檢查排名檔的指紋。回傳鎖住的方法名稱（例如 sumo_official）；沒有這個檔就回傳空的。"""
    f = P.OUT / name
    if not f.exists():
        return []
    frozen = json.loads(f.read_text(encoding="utf-8"))
    for k, h in frozen.items():
        if hashlib.sha256((P.OUT / k).read_bytes()).hexdigest() != h:
            sys.exit(f"排名被改過：{k}")
    return sorted({k.rsplit("ranking_", 1)[1][:-4] for k in frozen})


def ranks(path, gold):
    """在排名檔裡找到錯的那一行，回傳 (最好名次, 最差名次)。"""
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["assertion_id"] == gold:
            return int(r["best_rank"]), int(r["worst_rank"])


def main():
    # 要比較的方法：v5（對照組）＋所有鎖住的 SUMO 方法
    methods = ["v5"] + check_frozen("frozen.json")
    methods += [m for m in check_frozen("frozen_llm.json") if m not in methods]
    res, flags = defaultdict(list), defaultdict(Counter)
    for group, dom, case, _, _, base_f in P.all_cases():
        gold = GOLD[dom, case]
        row = {"v5": ranks(base_f, gold)}
        for m in methods[1:]:
            f = P.OUT / dom / case / f"ranking_{m}.csv"
            if f.exists():
                row[m] = ranks(f, gold)
                # 數這個方法每條檢查標了幾行、標對幾行
                for x in json.loads((P.OUT / dom / case / f"flags_{m}.json").read_text(encoding="utf-8")):
                    flags[m, group, x["check"]]["標了"] += 1
                    flags[m, group, x["check"]]["標對"] += x["assertion_id"] == gold
        # 每題同時算進「組別」和「domain」兩張表
        for g in (group, f"  {dom}"):
            res[g].append((case, row))
    lines = ["# SUMO 版成績", "", "期望名次＝(最好名次＋最差名次)/2，越小越好。Strict Top-1＝最差名次是 1。", ""]
    order = ["logistics", "fair178", "sep90"]
    for g in order + sorted(k for k in res if k.startswith("  ")):
        rows = res[g]
        lines.append(f"## {g.strip()}（{len(rows)} 案）" if not g.startswith("  ") else f"### {g.strip()}（{len(rows)} 案）")
        lines.append("| 方法 | 期望名次 | Strict Top-1/3/5 | 比 v5 好 | 比 v5 差 |")
        lines.append("|---|---:|---|---:|---:|")
        for m in methods:
            got = [(c, r[m]) for c, r in rows if m in r]
            if not got:
                continue
            e = sum(sum(x) / 2 for _, x in got) / len(got)
            top = "/".join(str(sum(x[1] <= n for _, x in got)) for n in (1, 3, 5))
            # 好／差用 (最好＋最差) 比，等於用期望名次比
            better = [c for c, r in rows if m in r and sum(r[m]) < sum(r["v5"])]
            worse = [c for c, r in rows if m in r and sum(r[m]) > sum(r["v5"])]
            lines.append(f"| {m} | {e:.2f} | {top} | {len(better)} {' '.join(better[:8])} | {len(worse)} {' '.join(worse[:8])} |")
        lines.append("")
    lines += ["## 每條檢查：標對／標了", "", "| 方法 | 組別 | 檢查 | 標對／標了 |", "|---|---|---|---|"]
    for (m, g, c), v in sorted(flags.items()):
        lines.append(f"| {m} | {g} | {c} | {v['標對']}／{v['標了']} |")
    (P.OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
