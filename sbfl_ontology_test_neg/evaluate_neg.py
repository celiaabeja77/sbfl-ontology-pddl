# 【這支程式在做什麼】對答案、算成績、寫報告。排名全部存好之後才執行，
# 是這個資料夾唯一讀正確答案（fault_injection 的 case.json）的程式。指標用原本的算法。
# 照搬 sbfl_ontology_test_fi/evaluate_fi.py，改的地方：
#   - 正解：刪前提 → 那個動作的前提空位；刪刪除效果 → 那個動作的刪除效果空位；多加新增效果 → 多出來的那一行
#   - 兩組草稿（s2、s4）並排報告，跑完不挑其中一個當成績
import csv
import hashlib
import re

import neg_paths as P
from evaluate import agg  # 原本的程式：算指標
from methods import LABEL
from tools_json import read_json, write_json

TYPE = {"DEL-PRE": "刪前提", "ADD-ADD": "多加新增效果", "DEL-DEL": "刪刪除效果"}
VNAME = {"s2": "草稿用 2 條", "s4": "草稿用 4 條"}
RULES = ["類別", "唯一狀態", "階層", "拿掉又加回", "動到固定的事", "狀態"]
norm = lambda s: re.sub(r"\s+", " ", (s or "").strip().lower())  # noqa: E731


def gold_of(m, rows):
    """正解是名單上的哪一個編號。"""
    a = m["action"].lower()
    by_id = {r["assertion_id"].lower(): r for r in rows}
    if m["operator"] == "DEL-PRE":
        return by_id[f"{a}.precondition_slot"]["assertion_id"], ""
    if m["operator"] == "DEL-DEL":
        return by_id[f"{a}.delete_effect_slot"]["assertion_id"], ""
    # 多加新增效果：先用編號找，再用內容核對
    row = by_id.get(f"{a}.{m['section']}[{m['index']}]")
    if row and norm(row["literal"]) == norm(m["new"]):
        return row["assertion_id"], ""
    hits = [r["assertion_id"] for r in rows if r["action"].lower() == a and ".effect[" in r["assertion_id"]
            and norm(r["literal"]) == norm(m["new"])]
    if len(hits) == 1:
        return hits[0], f"編號對不上，用內容找到 {hits[0]}"
    raise SystemExit(f"找不到正解：{m}")


def load_variant(v):
    for name, digest in read_json(P.OUT / v / "frozen.json").items():
        if hashlib.sha256((P.OUT / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"排名檔被改過：{name}")
    failed = read_json(P.OUT / v / "failed.json")
    cases, notes = [], []
    for dom_dir in sorted(p for p in P.DATA.iterdir() if p.is_dir()):
        d = dom_dir.name
        for entry in read_json(dom_dir / "traces/selection.json")["domains"]:
            case = entry["domain"]
            if f"{d}/{case}" in failed:
                continue
            m = read_json(P.FI_NEG / d / case / "case.json")["mutation"]
            folder = P.OUT / v / d / case
            load = lambda k: list(csv.DictReader(open(folder / f"ranking_{k}.csv", encoding="utf-8")))  # noqa: E731
            gold, note = gold_of(m, load("sbfl"))
            if note:
                notes.append(f"{case}：{note}")
            rec = {"domain": d, "case": case, "type": TYPE[m["operator"]], "gold": gold,
                   "flags": read_json(folder / "flags.json"), "info": read_json(folder / "info.json")}
            for k in LABEL:
                rows = load(k)
                g = next(r for r in rows if r["assertion_id"] == gold)
                rec[k] = {"in_candidates": True, "best": int(g["best_rank"]), "worst": int(g["worst_rank"]),
                          "expected": float(g["expected_rank"]), "n_rows": len(rows),
                          "top_group_size": max(int(r["worst_rank"]) for r in rows if r["best_rank"] == "1"),
                          "in_top_group": g["best_rank"] == "1"}
            cases.append(rec)
    return cases, notes, failed


def main():
    P.need_fi()
    data = {v: load_variant(v) for v in P.DRAFT_IDS}
    FAIR, SEP, ALL = "正式考試（7 個 domain）", "分開算的 3 個", "全部"

    def groups(cases):
        doms = sorted({c["domain"] for c in cases})
        return {FAIR: [c for c in cases if c["domain"] not in P.SEEN],
                SEP: [c for c in cases if c["domain"] in P.SEEN], ALL: cases,
                **{d: [c for c in cases if c["domain"] == d] for d in doms}}

    def diff(cs, a, b):
        x = [c[b]["expected"] - c[a]["expected"] for c in cs]
        return sum(v < 0 for v in x), sum(v > 0 for v in x)

    def prec(cs, rule):
        hit = [(c, f) for c in cs for f in c["flags"] if rule in f["rules"]]
        return sum(f["assertion_id"] == c["gold"] for c, f in hit), len(hit), len({c["case"] for c, _ in hit})

    out = {}
    top = lambda s: "/".join(str(s[f"strict_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    tie = lambda s: "/".join(str(s[f"tie_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    L = ["# 用 130 題反例考（新規則已拿掉）", "",
         "排名全部存好才對答案，對完沒有再改。檢查和排名方法照搬公平測試，一條都不改。",
         "SBFL 用 S1、S2、N1、N2；反例在錯誤 Domain 上跑得完就算失敗。名單每個動作有三種空位（新增效果、前提、刪除效果）。",
         "新的前提空位、刪除效果空位不交給任何檢查，只用 SBFL 排。",
         "草稿只用成功計畫學，分兩組並排：草稿用 2 條（S1、S2）、草稿用 4 條（S1～S4）。SBFL 兩組完全一樣。",
         "分開算的 domain：" + "、".join(f"{d}（{why}）" for d, why in P.SEEN.items()) + "。childsnack 之前沒跑過，算在正式考試。", ""]
    for v, (cases, notes, failed) in data.items():
        g = groups(cases)
        out[v] = {"summary": {k: {m: agg(cs, m) for m in LABEL} for k, cs in g.items()}, "per_case": cases,
                  "notes": notes, "failed": failed}
        L += [f"# {VNAME[v]}", "", f"跑不起來：{len(failed)} 案" + (f"（{'、'.join(failed)}）" if failed else ""), ""]
        for k in (FAIR, SEP, ALL):
            cs = g[k]
            L += [f"## {k}（{len(cs)} 案）", "",
                  "| 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 期望名次 | 最前群組大小 | 正解在最前群組 | 比 SBFL 變好／變差 |",
                  "|---|---|---|---:|---:|---:|---|"]
            for m in LABEL:
                s = out[v]["summary"][k][m]
                b, w = diff(cs, "sbfl", m)
                L.append(f"| {LABEL[m]} | {top(s)} | {tie(s)} | {s['mean_expected_rank']:.2f} | "
                         f"{s['mean_top_group_size']:.2f} | {s['gold_in_top_group']} | {b}／{w} |")
            L.append("")
        fair = g[FAIR]
        L += ["## 依錯誤種類（正式考試，期望名次）", "",
              "| 錯誤種類（案數） | " + " | ".join(LABEL.values()) + " |", "|---|" + "---:|" * len(LABEL)]
        for t in TYPE.values():
            cs = [c for c in fair if c["type"] == t]
            if cs:
                L.append(f"| {t}（{len(cs)}） | " + " | ".join(f"{agg(cs, m)['mean_expected_rank']:.2f}" for m in LABEL) + " |")
        doms = sorted({c["domain"] for c in cases})
        L += ["", "## 每個 domain 的期望名次", "", "| Domain（案數） | " + " | ".join(LABEL.values()) + " |",
              "|---|" + "---:|" * len(LABEL)]
        for d in doms:
            mark = "＊" if d in P.SEEN else ""
            L.append(f"| {d}{mark}（{len(g[d])}） | " + " | ".join(
                f"{out[v]['summary'][d][m]['mean_expected_rank']:.2f}" for m in LABEL) + " |")
        L += ["", "＊分開算的 domain。", "", "## 每條檢查標得準不準（標對幾行／標了幾行，括號是案數）", "",
              "| 檢查 | 正式考試 | 分開算的 3 個 |", "|---|---|---|"]
        for r in RULES:
            L.append(f"| {r} | " + " | ".join("{}／{}（{} 案）".format(*prec(g[k], r)) for k in (FAIR, SEP)) + " |")
        n_rows = sum(c["sbfl"]["n_rows"] for c in fair) / len(fair)
        L += ["", f"正式考試平均每案 {n_rows:.1f} 行候選（含三種空位）。"]
        if notes:
            L += ["", "## 對答案時的備註", ""] + [f"- {x}" for x in notes]
        L.append("")
    # 兩組草稿逐案比（只比 v5 關掉唯一狀態，也就是正式方法）
    a, b = data["s2"][0], data["s4"][0]
    pair = {(c["domain"], c["case"]): c for c in a}
    both = [(pair[(c["domain"], c["case"])], c) for c in b if (c["domain"], c["case"]) in pair]
    better = sum(y["v5_drop"]["expected"] < x["v5_drop"]["expected"] for x, y in both)
    worse = sum(y["v5_drop"]["expected"] > x["v5_drop"]["expected"] for x, y in both)
    L += ["# 兩組草稿比一比（正式方法：v5 關掉唯一狀態）", "",
          f"兩組都跑得起來的 {len(both)} 案：草稿用 4 條比用 2 條，變好 {better} 案、變差 {worse} 案、一樣 {len(both) - better - worse} 案。"]
    write_json(P.OUT / "summary.json", out)
    (P.OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
