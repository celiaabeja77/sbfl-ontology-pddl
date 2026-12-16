# 【這支程式在做什麼】對答案、算成績、寫報告。排名全部存好之後才執行，
# 是這個資料夾唯一讀正確答案（fault_injection 的 case.json）的程式。指標用原本的算法。
import csv
import hashlib
import re

import fi_paths as P
from evaluate import agg  # 原本的程式：算指標
from methods import LABEL
from tools_json import read_json, write_json

RULES = ["類別", "唯一狀態", "階層", "拿掉又加回", "動到固定的事", "狀態"]
TYPE = {"ADD-PRE": "多加前提", "DEL-ADD": "刪新增效果", "ADD-DEL": "多加刪除效果",
        "REP-PARAM": "換參數", "NEG": "條件改成否定", "REP-PRED": "換 predicate"}
norm = lambda s: re.sub(r"\s+", " ", (s or "").strip().lower())  # noqa: E731


# 正解是哪一行：刪新增效果 → 那個動作的空位；其他 → 被改的那一行（用內容再核對一次）
def gold_of(m, rows):
    a = m["action"].lower()
    # 動作名稱的大小寫照排名檔（driverlog 的動作是大寫）
    by_id = {r["assertion_id"].lower(): r for r in rows}
    if m["operator"] == "DEL-ADD":
        return by_id[f"{a}.add_effect_slot"]["assertion_id"], ""
    row = by_id.get(f"{a}.{m['section']}[{m['index']}]")
    gid = row["assertion_id"] if row else None
    if row and norm(row["literal"]) == norm(m["new"]):
        return gid, ""
    hits = [r["assertion_id"] for r in rows if r["action"].lower() == a and m["section"] in r["assertion_id"]
            and norm(r["literal"]) == norm(m["new"])]
    if len(hits) == 1:
        return hits[0], f"編號對不上，用內容找到 {hits[0]}"
    raise SystemExit(f"找不到正解：{m}")


def main():
    for name, digest in read_json(P.OUT / "frozen.json").items():
        if hashlib.sha256((P.OUT / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"排名檔被改過：{name}")
    cases, notes = [], []
    for dom_dir in sorted(p for p in P.DATA.iterdir() if p.is_dir()):
        d = dom_dir.name
        for entry in read_json(dom_dir / "traces/selection.json")["domains"]:
            case = entry["domain"]
            m = read_json(P.FI / d / case / "case.json")["mutation"]
            folder = P.OUT / d / case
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
                          "expected": float(g["expected_rank"]),
                          "top_group_size": max(int(r["worst_rank"]) for r in rows if r["best_rank"] == "1"),
                          "in_top_group": g["best_rank"] == "1"}
            cases.append(rec)
    doms = sorted({c["domain"] for c in cases})
    fair = [c for c in cases if c["domain"] not in P.SEEN]
    groups = {"真正的考試（6 個 domain）": fair, "分開算的 3 個": [c for c in cases if c["domain"] in P.SEEN],
              "全部 268 案": cases, **{d: [c for c in cases if c["domain"] == d] for d in doms}}
    summary = {g: {k: agg(cs, k) for k in LABEL} for g, cs in groups.items()}

    def diff(cs, a, b):
        x = [c[b]["expected"] - c[a]["expected"] for c in cs]
        return sum(v < 0 for v in x), sum(v > 0 for v in x)

    def prec(cs, rule, fixed_only=False):
        hit = [(c, v) for c in cs for v in c["flags"] if rule in v["rules"] and (not fixed_only or v["改過的動到固定的事"])]
        return sum(v["assertion_id"] == c["gold"] for c, v in hit), len(hit), len({c["case"] for c, _ in hit})
    write_json(P.OUT / "summary.json", {"summary": summary, "per_case": cases, "notes": notes})

    top = lambda s: "/".join(str(s[f"strict_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    tie = lambda s: "/".join(str(s[f"tie_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    L = ["# 用 fault_injection 的 268 案考所有版本", "",
         "規則在考試前鎖住，全部照搬（已確認在舊的 86 案上名次一模一樣）。排名全部存好才對答案，對完沒有再改。",
         "「前提是否定」的行不套規則，只用 SBFL 排（為了跑得起來，不是改規則）。",
         f"分開算的 domain：" + "、".join(f"{d}（{why}）" for d, why in P.SEEN.items()) + "。", ""]
    for g in ("真正的考試（6 個 domain）", "分開算的 3 個", "全部 268 案"):
        cs = groups[g]
        L += [f"## {g}（{len(cs)} 案）", "",
              "| 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 期望名次 | 最前群組大小 | 正解在最前群組 | 比 SBFL 變好／變差 |",
              "|---|---|---|---:|---:|---:|---|"]
        for k in LABEL:
            s = summary[g][k]
            b, w = diff(cs, "sbfl", k)
            L.append(f"| {LABEL[k]} | {top(s)} | {tie(s)} | {s['mean_expected_rank']:.2f} | "
                     f"{s['mean_top_group_size']:.2f} | {s['gold_in_top_group']} | {b}／{w} |")
        L.append("")
    L += ["## 每個 domain 的期望名次", "", "| Domain（案數） | " + " | ".join(LABEL.values()) + " |", "|---|" + "---:|" * len(LABEL)]
    for d in doms:
        mark = "＊" if d in P.SEEN else ""
        L.append(f"| {d}{mark}（{len(groups[d])}） | " + " | ".join(f"{summary[d][k]['mean_expected_rank']:.2f}" for k in LABEL) + " |")
    L += ["", "＊分開算的 domain。", "", "## 依錯誤種類（真正的考試，期望名次）", "",
          "| 錯誤種類（案數） | " + " | ".join(LABEL.values()) + " |", "|---|" + "---:|" * len(LABEL)]
    for t in TYPE.values():
        cs = [c for c in fair if c["type"] == t]
        if cs:
            L.append(f"| {t}（{len(cs)}） | " + " | ".join(f"{agg(cs, k)['mean_expected_rank']:.2f}" for k in LABEL) + " |")
    L += ["", "## 相鄰版本逐案比（變好／變差）", "", "| 比較 | 真正的考試 | 分開算的 3 個 |", "|---|---|---|"]
    keys = list(LABEL)
    for a, b in zip(keys, keys[1:]):
        L.append(f"| {LABEL[a]} → {LABEL[b]} | " + " | ".join("{}／{}".format(*diff(groups[g], a, b))
                                                            for g in ("真正的考試（6 個 domain）", "分開算的 3 個")) + " |")
    L += ["", "## 每條檢查標得準不準（標對幾行／標了幾行，括號是案數）", "",
          "| 檢查 | 真正的考試 | 分開算的 3 個 |", "|---|---|---|"]
    for r in RULES:
        L.append(f"| {r} | " + " | ".join("{}／{}（{} 案）".format(*prec(groups[g], r)) for g in ("真正的考試（6 個 domain）", "分開算的 3 個")) + " |")
    L.append("| 動到固定的事（v5 改過的） | " + " | ".join("{}／{}（{} 案）".format(*prec(groups[g], "動到固定的事", True))
                                                  for g in ("真正的考試（6 個 domain）", "分開算的 3 個")) + " |")
    n_named = sum(c["info"]["有名字的類別"] for c in fair) / len(fair)
    n_all = sum(c["info"]["全部類別"] for c in fair) / len(fair)
    L += ["", f"草稿：真正的考試平均每案 {n_all:.1f} 類東西，其中 {n_named:.1f} 類的狀態全部取到名字（才能用類別、唯一狀態檢查）。"]
    if notes:
        L += ["", "## 對答案時的備註", ""] + [f"- {x}" for x in notes]
    (P.OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
