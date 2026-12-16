# 【這支程式在做什麼】把兩個改動加進「現在最好的方法」，重新排名。
#
# 現在最好的方法＝SBFL＋規則 1～5＋LOCM 規則（sbfl_ontology_locm）
#   改動一：加上規則「階層」（hierarchy.py）
#   改動二：規則 1～5 改用刪過「拿掉又加回」的草稿（clean_draft.py）
# 為了看出每個改動各自的效果，兩個改動分開排一次，也合起來排一次。
#
# 【不偷看答案】這支程式不讀正確答案。排完後把每個排名檔的指紋存進 frozen.json，
# 對答案時會檢查有沒有被改過。
import csv
import hashlib

import hier_paths as P  # 一定要第一個 import：設定好搜尋路徑
import clean_draft
import hierarchy
import locm_rules  # LOCM 規則版的程式，只借用，不修改
from pddl_io import read_domain_full  # 原本的程式：讀錯誤 Domain（要檢查的對象）
from rank_lines import rank  # LOCM 規則版的排名方法，只借用
from rerank import load_candidates, reason  # 原本的程式：讀 SBFL 名次、規則 1～5

# (代號, 用 LOCM 規則嗎, 用規則「階層」嗎, 用規則 1～5 嗎, 規則 1～5 用刪過的草稿嗎)
METHODS = [("sbfl", False, False, False, False),
           ("base", False, False, True, False),
           # 現在最好的方法，應該和 sbfl_ontology_locm 的結果一樣
           ("locm_base", True, False, True, False),
           # 只加改動二
           ("locm_base_clean", True, False, True, True),
           # 只加改動一
           ("locm_hier_base", True, True, True, False),
           # 兩個都加
           ("locm_hier_base_clean", True, True, True, True)]


def main():
    frozen = {}
    for case in P.case_ids():
        # ── 讀資料 ──（不讀錯誤 Domain 的前提和效果來建草稿，只拿它當檢查對象）
        plans, problems, preds, params = P.load_inputs(case)
        draft = P.load_draft(case)
        _, dom = read_domain_full(P.DATA / case / "domain.pddl")
        rows = load_candidates(case, dom)

        # ── 改動二：刪掉「拿掉又加回」 ──
        cleaned, removed = clean_draft.clean(draft)
        # ── 改動一：建階層 ──
        h = hierarchy.build(draft, plans, problems, preds)
        _, _, label = locm_rules.learn(draft)

        # ── 檢查 ──
        base_plans = {False: reason(rows, draft, dom, True)[0],      # 原本的草稿
                      True: reason(rows, cleaned, dom, True)[0]}     # 刪過的草稿
        found_locm = locm_rules.violations(rows, draft, params)
        found_hier = hierarchy.violations(rows, draft, h, label)

        # 存下中間結果，方便檢查
        P.write_json(P.OUT / case / "cleaned.json", removed)
        P.write_json(P.OUT / case / "hierarchy.json", {
            "describe": hierarchy.describe(h, label),
            "allowed": {f"{p}/{j + 1}": v for (p, j), v in sorted(h["allowed"].items())},
            "maybe": {f"{p}/{j + 1}": sorted(v) for (p, j), v in sorted(h["maybe"].items())}})
        P.write_json(P.OUT / case / "violations.json", [
            {"assertion_id": r["assertion_id"], "literal": r["literal"],
             "rules": {**found_locm.get(r["assertion_id"], {}),
                       **({"階層": found_hier[r["assertion_id"]]} if r["assertion_id"] in found_hier else {})}}
            for r in rows if r["assertion_id"] in found_locm or r["assertion_id"] in found_hier])

        # ── 排名 ──
        for name, use_locm, use_hier, use_base, use_clean in METHODS:
            # 每一行的分數＝（是否可疑, 規則 1～5 的分數）；可疑的排前面，同樣可疑再比規則 1～5
            def why(k):
                out = dict(found_locm.get(k, {})) if use_locm else {}
                if use_hier and k in found_hier:
                    out["階層"] = found_hier[k]
                return out
            score = {r["assertion_id"]: (int(bool(why(r["assertion_id"]))),
                                         len(base_plans[use_clean].get(r["assertion_id"], [])) if use_base else 0)
                     for r in rows}
            path = P.OUT / case / f"ranking_{name}.csv"
            with open(path, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["assertion_id", "action", "component_type", "literal", "ochiai", "可疑",
                            "規則1～5分數", "best_rank", "worst_rank", "expected_rank", "理由"])
                for r, best, worst in rank(rows, True, score):
                    k = r["assertion_id"]
                    w.writerow([k, r["action"], r["component_type"], r["literal"], r["ochiai"], *score[k],
                                best, worst, (best + worst) / 2, "；".join(f"【{n}】{t}" for n, t in why(k).items())])
            frozen[f"{case}/{path.name}"] = hashlib.sha256(path.read_bytes()).hexdigest()
    P.write_json(P.OUT / "frozen.json", frozen)
    print("ranked", len(P.case_ids()), "cases,", len(METHODS), "methods")


if __name__ == "__main__":
    main()
