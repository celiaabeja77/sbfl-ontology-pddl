# 【這支程式在做什麼】
# 對答案、算成績、寫報告。
#
# 【流程】
#   1. 檢查排名檔的指紋，確認排名沒有被改過
#   2. 讀正確答案，看每一案的正解排第幾名
#   3. 算成績
#   4. 確認「只用 SBFL」和「規則 1～5」的成績和原本一樣，代表這裡沒有算錯
#   5. 寫報告 results/report.md
#
# 所有排名都算完之後才執行，是這個資料夾唯一讀正確答案的程式。
# 指標的算法直接用原本 evaluate.py 的，所以可以和原本的結果比較。
import csv
import hashlib

from common import DATA, DRAFT_RES, OUT, read_json, write_json
from evaluate import TYPE, agg, gold_candidate  # 原本的程式：找正解、算指標

# 每種方法在報告裡的名稱
LABEL = {"sbfl": "SBFL-only", "base": "規則 1～5（原本最好的）", "locm": "LOCM 規則",
         "locm_base": "LOCM 規則＋規則 1～5", "nosbfl_locm_base": "LOCM 規則＋規則 1～5（不用 SBFL）"}
# 「依錯誤類型」那張表要列的方法
MAIN = ["sbfl", "base", "locm", "locm_base"]
# 兩條 LOCM 規則的名稱
RULES = ["類別", "唯一狀態"]


def main():
    # ════════ 1. 檢查指紋 ════════
    # 重算每個排名檔的指紋，和排名時存的比較。不一樣就停止，
    # 確認排名在對答案之前就固定了，沒有被改過
    for name, digest in read_json(OUT / "frozen.json").items():
        if hashlib.sha256((OUT / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"排名檔被改過：{name}")

    # ════════ 2. 對答案 ════════
    # 讀正確答案：每案錯在哪一行。cases 收集每一案的結果
    cases = []
    for m in read_json(DATA / "evaluation/case_manifest.json"):
        case = m["case_id"]
        # 判斷這一案是哪種錯誤：
        #   原本有、現在也有 → 替換（一行被換成另一行）
        #   只有原本有       → 刪除（少了一行）
        #   只有現在有       → 新增（多了一行）
        typ = "替換" if m["original_assertion"] and m["replacement_assertion"] else (
            "純刪除" if m["original_assertion"] else "純新增")
        rec = {"case": case, "type": TYPE[typ]}
        # 每種方法都看一次正解排第幾
        for method in LABEL:
            rows = list(csv.DictReader(open(OUT / case / f"ranking_{method}.csv", encoding="utf-8")))
            # gold：正解是哪一行的編號。刪除類沒有寫錯的行，正解是那個動作的空位
            gold = rec.setdefault("gold", gold_candidate(m, rows))
            # g：正解在排名檔裡的那一列
            g = next((r for r in rows if r["assertion_id"] == gold), None)
            # 記下這個方法的結果：
            #   in_candidates ：正解有沒有在候選清單裡
            #   best、worst   ：正解的最好、最差名次
            #   expected      ：期望名次（最好和最差的平均）
            #   top_group_size：並列第一有幾行
            #   in_top_group  ：正解有沒有並列第一
            rec[method] = {"in_candidates": g is not None,
                           "best": int(g["best_rank"]) if g else None, "worst": int(g["worst_rank"]) if g else None,
                           "expected": float(g["expected_rank"]) if g else None,
                           "top_group_size": max(int(r["worst_rank"]) for r in rows if r["best_rank"] == "1"),
                           "in_top_group": bool(g) and g["best_rank"] == "1"}
        # flagged：LOCM 規則在這一案標了哪些可疑的行
        rec["flagged"] = read_json(OUT / case / "violations.json")
        # gold_flagged：正解有沒有被標到
        rec["gold_flagged"] = any(v["assertion_id"] == rec["gold"] for v in rec["flagged"])
        cases.append(rec)

    # ════════ 3. 算成績 ════════
    # 分四組統計：全部、新增、刪除、替換
    groups = {"全部": cases, **{t: [c for c in cases if c["type"] == t] for t in ("新增", "刪除", "替換")}}
    # agg 算出每組、每種方法的成績：
    #   Strict Top-K   ：同分時算最差名次，排進前 K 名的案例數
    #   Tie-aware Top-K：同分時算最好名次，排進前 K 名的案例數
    #   另外還有平均期望名次、並列第一平均幾行、正解並列第一的案例數
    summary = {g: {m: agg(cs, m) for m in LABEL} for g, cs in groups.items()}

    # ════════ 4. 確認沒有算錯 ════════
    # 「SBFL-only」和「規則 1～5」以前算過，這裡應該要算出一樣的成績。
    # 不一樣代表這裡的算法跑掉了，就停止
    old = read_json(DRAFT_RES / "summary.json")["summary"]["全部 30 案"]
    for m in ("sbfl", "base"):
        if old[m] != summary["全部"][m]:
            raise SystemExit(f"{m} 和原本的成績不同：{old[m]} / {summary['全部'][m]}")

    # 兩條 LOCM 規則各標了幾案（cases）、幾行（lines），其中幾行是正解（correct）
    rules = {}
    for rule in RULES:
        # hit：這條規則標到的所有行
        hit = [(c, v) for c in cases for v in c["flagged"] if rule in v["rules"]]
        rules[rule] = {"cases": len({c["case"] for c, _ in hit}), "lines": len(hit),
                       "correct": sum(v["assertion_id"] == c["gold"] for c, v in hit)}

    # 逐案比較「加 LOCM 規則」和「只有規則 1～5」。
    # 相減小於 0＝名次變前面＝變好；大於 0＝變差；等於 0＝一樣
    diff = {c["case"]: c["locm_base"]["expected"] - c["base"]["expected"] for c in cases}
    better, worse = [k for k, d in diff.items() if d < 0], [k for k, d in diff.items() if d > 0]
    # 所有數字存成 summary.json
    write_json(OUT / "summary.json", {"summary": summary, "rules": rules, "better": better, "worse": worse, "per_case": cases})

    # ════════ 5. 寫報告 ════════
    # 兩個小工具：
    #   top   把 Top-1、3、5 寫成 16/24/25 這種格式
    #   names 把案例名稱用頓號連起來，沒有就寫「無」
    top = lambda s, k: "/".join(str(s[f"{k}_top{n}"]) for n in (1, 3, 5))  # noqa: E731
    names = lambda cs: "、".join(cs) or "無"  # noqa: E731
    # 有標出可疑行的案例
    flagged = [c for c in cases if c["flagged"]]
    # L 是報告的每一行文字，最後一起寫進檔案
    # 主表：五種方法的成績
    L = ["# SBFL＋規則 1～5＋LOCM 規則：結果", "",
         "兩條規則來自 LOCM 的假設，對答案之前就定好。但決定用這兩條時，已經看過這 30 案，所以還要換 domain 驗證。", "",
         "## 主表（30 案）", "",
         "| 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 期望名次 | 最前群組大小 | 正解在最前群組 |", "|---|---|---|---:|---:|---:|"]
    for m in LABEL:
        s = summary["全部"][m]
        L.append(f"| {LABEL[m]} | {top(s, 'strict')} | {top(s, 'tie')} | {s['mean_expected_rank']:.2f} | "
                 f"{s['mean_top_group_size']:.2f} | {s['gold_in_top_group']} |")
    # 第二張表：新增、刪除、替換分開看
    L += ["", f"LOCM 規則＋規則 1～5 和規則 1～5 逐案比：{len(better)} 案變好（{names(better)}）、{len(worse)} 案變差（{names(worse)}）。", "",
          "## 依錯誤類型", "", "格子內是 Strict Top-1/3/5，逗號後是期望名次。", "",
          "| 錯誤類型（案數） | " + " | ".join(LABEL[m] for m in MAIN) + " |", "|---|" + "---|" * len(MAIN)]
    L += [f"| {t}（{len(groups[t])}） | " + " | ".join(
        f"{top(summary[t][m], 'strict')}，{summary[t][m]['mean_expected_rank']:.2f}" for m in MAIN) + " |"
        for t in ("新增", "刪除", "替換")]
    # 第三張表：兩條規則各標對幾行
    L += ["", "## LOCM 規則標得準不準", "",
          f"30 案中有 {len(flagged)} 案標出可疑的行，其中 {sum(c['gold_flagged'] for c in cases)} 案標到正解。", "",
          "| 規則 | 標了幾案 | 標了幾行 | 標對幾行 |", "|---|---:|---:|---:|"]
    L += [f"| {r} | {x['cases']} | {x['lines']} | {x['correct']} |" for r, x in rules.items()]
    # 第四張表：每一案標了哪些行、名次怎麼變
    L += ["", "## 逐案（有標出可疑行的）", "", "| 案例 | 類型 | 正解 | LOCM 規則標到的行 | 規則 1～5 名次 | 加 LOCM 規則的名次 |", "|---|---|---|---|---|---|"]
    for c in flagged:
        lines = "、".join(f"{v['assertion_id']}（{'／'.join(v['rules'])}）" for v in c["flagged"])
        L.append(f"| {c['case']} | {c['type']} | {c['gold']} | {lines} | {c['base']['best']}～{c['base']['worst']} | "
                 f"{c['locm_base']['best']}～{c['locm_base']['worst']} |")
    # 寫進檔案，也印在畫面上
    (OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
