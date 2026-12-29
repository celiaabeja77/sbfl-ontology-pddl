# 【這支程式在做什麼】誤報檢查：把兩條新規則套在公平測試的正例上，數它們抓了幾個空位。
# 只用正例，完全不碰反例。正例原本的成績（v5 的 10.72）不改，這裡只數數字。
#
# 正例的錯都是「多寫」或「寫錯」，沒有少寫前提或少寫刪除，所以：
#   - 抓在「沒被改錯的動作」上 → 那個動作是對的，一定是誤報
#   - 抓在「被改錯的動作」上 → 可能真的看到問題（例如換參數），只是正解不是空位
#
# 順序：先把所有正例的抓法算完、存檔，之後才讀答案（fault_injection 的 case.json）分類。
# 草稿用公平測試已經存好的 ontology_base.json（4 條正確計畫學的），不重算。
# 執行：python sbfl_ontology_test_neg/false_alarm_check.py
import json
from collections import Counter

import neg_paths as P
import slot_rules
from pddl_io import read_domain_full

FI_TEST = P.ROOT / "sbfl_ontology_test_fi"
OUT = P.HERE / "results_false_alarm"


def main():
    OUT.mkdir(exist_ok=True)
    # 第 1 步：算抓法（不讀答案）
    flags = {}
    for f in sorted((FI_TEST / "results").glob("*/*/ontology_base.json")):
        d, case = f.parent.parent.name, f.parent.name
        _, dom = read_domain_full(FI_TEST / "data" / d / "cases" / case / "domain.pddl")
        flags[f"{d}/{case}"] = slot_rules.missing_slots(json.loads(f.read_text(encoding="utf-8")), dom)
    (OUT / "flags.json").write_text(json.dumps(flags, ensure_ascii=False, indent=1), encoding="utf-8")

    # 第 2 步：存好之後才讀答案，只用來分「被改錯的動作」和「其他動作」
    if not P.FI_POS.is_dir():
        raise SystemExit(f"找不到正例答案：{P.FI_POS}（請設定 FAULT_INJECTION_DIR）")
    rows = []
    for key, fl in flags.items():
        d, case = key.split("/")
        m = json.loads((P.FI_POS / d / case / "case.json").read_text(encoding="utf-8"))["mutation"]
        for slot in fl:
            a, kind = slot.split(".")
            rows.append({"domain": d, "case": case, "slot": slot, "kind": kind, "type": m["operator"],
                         "on_mutated_action": a.lower() == m["action"].lower()})
    cases_by_dom = Counter(k.split("/")[0] for k in flags)

    def table(title, doms):
        n = sum(cases_by_dom[d] for d in doms)
        rs = [r for r in rows if r["domain"] in doms]
        fa = [r for r in rs if not r["on_mutated_action"]]
        L = [f"## {title}（{n} 案）", "",
             "| | 前提空位 | 刪除效果空位 | 合計 |", "|---|---:|---:|---:|"]
        for label, sel in (("抓在其他動作上（一定是誤報）", fa),
                           ("抓在被改錯的動作上", [r for r in rs if r["on_mutated_action"]])):
            c = Counter(r["kind"] for r in sel)
            L.append(f"| {label} | {c['precondition_slot']} | {c['delete_effect_slot']} | {len(sel)} |")
        L += ["", f"有誤報的案例：{len({r['case'] for r in fa})}／{n} 案；平均每案誤報 {len(fa) / n:.2f} 個空位。", ""]
        return L

    doms = sorted(cases_by_dom)
    fair = [d for d in doms if d not in P.SEEN]
    L = ["# 新規則的誤報檢查（只用正例）", "",
         "兩條新規則（少了前提、少了刪除）套在公平測試的正例上。草稿用公平測試存好的 ontology_base.json。",
         "正例沒有少寫前提或少寫刪除，所以抓在「其他動作」上的一定是誤報。正例原本的成績不改。",
         f"有草稿的案例共 {len(flags)} 案（公平測試裡跑不起來的案例沒有草稿，不算）。", ""]
    L += table("正式考試（" + "、".join(fair) + "）", fair)
    L += table("分開算的（" + "、".join(d for d in doms if d in P.SEEN) + "）", [d for d in doms if d in P.SEEN])
    L += ["## 每個 domain", "", "| Domain（案數） | 誤報：前提空位 | 誤報：刪除效果空位 | 有誤報的案例 |", "|---|---:|---:|---:|"]
    for d in doms:
        fa = [r for r in rows if r["domain"] == d and not r["on_mutated_action"]]
        c = Counter(r["kind"] for r in fa)
        L.append(f"| {d}（{cases_by_dom[d]}） | {c['precondition_slot']} | {c['delete_effect_slot']} | "
                 f"{len({r['case'] for r in fa})} |")
    (OUT / "detail.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
