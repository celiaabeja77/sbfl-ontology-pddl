# 【這支程式在做什麼】
# 用 LOCM 規則檢查錯誤 Domain，把可疑的行排到前面。
#
# 【流程】每一案都做這四步：
#   1. 讀 SBFL 的結果（原本算好的，不重算）
#   2. 算規則 1～5 的分數（用原本的程式）
#   3. 用 LOCM 規則找出可疑的行（用 locm_rules.py）
#   4. 重新排名，存成 results/Hxx/ranking_方法.csv
#
# 【不偷看答案】
# 這支程式不讀正確答案。全部排完後，把每個排名檔的指紋存進 frozen.json，
# 對答案時會檢查指紋，確認排名沒有被改過。
import csv
import hashlib
import math

import locm_rules
from common import DATA, OUT, case_ids, load_draft, load_inputs, write_json
from pddl_io import read_domain_full  # 原本的程式：讀錯誤 Domain（要檢查的對象）
from rerank import load_candidates, reason  # 原本的程式：讀 SBFL 名次、規則 1～5

# 要比較的五種方法：(代號, 用 SBFL 嗎, 用 LOCM 規則嗎, 用規則 1～5 嗎)
#   sbfl             只用 SBFL
#   base             SBFL＋規則 1～5（原本最好的）
#   locm             SBFL＋LOCM 規則
#   locm_base        SBFL＋LOCM 規則＋規則 1～5（這次的方法）
#   nosbfl_locm_base LOCM 規則＋規則 1～5，不用 SBFL
METHODS = [("sbfl", True, False, False),
           ("base", True, False, True),
           ("locm", True, True, False),
           ("locm_base", True, True, True),
           # 不用 SBFL 的對照，看 SBFL 有沒有幫助
           ("nosbfl_locm_base", False, True, True)]


# 排名：分數大的在前面，同分的共用一個名次區間。
#   rows    ：錯誤 Domain 的每一行
#   use_sbfl：要不要用 SBFL
#   score   ：每一行的分數，寫成（是否可疑, 規則 1～5 的分數）
# 回傳 [(行, 最好名次, 最差名次), ...]
def rank(rows, use_sbfl, score):
    # SBFL 的最高分
    top = max(r["ochiai"] for r in rows)
    # group：要重排的行。用 SBFL：只重排並列第一的那一群；不用 SBFL：全部一起排
    # （分數是小數，用 isclose 比較，避免小數誤差）
    group = [r for r in rows if not use_sbfl or math.isclose(r["ochiai"], top)]
    # rest：不重排的行。不用 SBFL 時是空的
    rest = [r for r in rows if use_sbfl and not math.isclose(r["ochiai"], top)]
    # 分數大的排前面。分數有兩個數字，先比第一個，一樣再比第二個。
    # 例：(1, 0) 排在 (0, 2) 前面，因為 1 > 0，代表可疑的行優先
    group.sort(key=lambda r: score[r["assertion_id"]], reverse=True)

    # 給名次。同分的行共用一個名次區間，例如：
    #   行   分數     名次
    #   A   (1, 0)   1～1
    #   B   (0, 2)   2～3
    #   C   (0, 2)   2～3   ← B、C 同分
    #   D   (0, 0)   4～4
    # i 是同分群的開頭，j 往後找到同分群的結尾
    out, i = [], 0
    while i < len(group):
        j = i
        while j < len(group) and score[group[j]["assertion_id"]] == score[group[i]["assertion_id"]]:
            j += 1
        # 程式從 0 開始數，名次從 1 開始，所以最好名次是 i + 1；最差名次是 j
        out += [(r, i + 1, j) for r in group[i:j]]
        # 跳到下一群
        i = j
    # 群組外的維持 SBFL 原本的名次
    return out + [(r, int(r["best_rank"]), int(r["worst_rank"])) for r in rest]


def main():
    # 記錄每個排名檔的指紋
    frozen = {}
    # 30 案一案一案做
    for case in case_ids():
        # ── 讀資料 ──
        # params：每個動作的參數。load_inputs 回傳的其他三個這裡用不到
        _, _, _, params = load_inputs(case)
        # draft：LOCM 學到的草稿
        draft = load_draft(case)
        # dom：錯誤 Domain 的內容
        _, dom = read_domain_full(DATA / case / "domain.pddl")
        # rows：錯誤 Domain 的每一行，加上 SBFL 的分數和名次
        rows = load_candidates(case, dom)

        # ── 檢查 ──
        # 規則 1～5（直接用原本的程式算）：每一行得到哪些計畫支持，支持的計畫數就是分數
        base_plans, _ = reason(rows, draft, dom, True)
        # LOCM 規則：找出可疑的行
        found = locm_rules.violations(rows, draft, params)
        # 把可疑的行和理由存起來，想知道某一行為什麼被標，看這個檔
        write_json(OUT / case / "violations.json",
                   [{"assertion_id": r["assertion_id"], "literal": r["literal"], "rules": found[r["assertion_id"]]}
                    for r in rows if r["assertion_id"] in found])

        # ── 排名：五種方法各排一次 ──
        for name, use_sbfl, use_locm, use_base in METHODS:
            # 每一行的分數＝（是否可疑, 規則 1～5 的分數）
            #   第一個數字：LOCM 規則標為可疑＝1，沒有＝0。這個方法不用 LOCM 就都是 0
            #   第二個數字：規則 1～5 的分數。這個方法不用規則 1～5 就都是 0
            # 只用 SBFL 時兩個都是 0，所以全部同分，等於沒有重排
            score = {r["assertion_id"]: (int(use_locm and r["assertion_id"] in found),
                                         len(base_plans.get(r["assertion_id"], [])) if use_base else 0) for r in rows}
            # 寫成 CSV，一行一列
            path = OUT / case / f"ranking_{name}.csv"
            with open(path, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["assertion_id", "action", "component_type", "literal", "ochiai", "違反LOCM規則",
                            "規則1～5分數", "best_rank", "worst_rank", "expected_rank", "理由"])
                for r, best, worst in rank(rows, use_sbfl, score):
                    k = r["assertion_id"]
                    # 這一行為什麼可疑（這個方法不用 LOCM 就留空）
                    why = found.get(k, {}) if use_locm else {}
                    # 期望名次＝最好名次和最差名次的平均，例如 2～3 → 2.5
                    w.writerow([k, r["action"], r["component_type"], r["literal"], r["ochiai"], *score[k],
                                best, worst, (best + worst) / 2, "；".join(f"【{n}】{t}" for n, t in why.items())])
            # 算這個檔的指紋（sha256）。檔案只要改一個字，指紋就會不同
            frozen[f"{case}/{path.name}"] = hashlib.sha256(path.read_bytes()).hexdigest()
    # 全部排完，存指紋
    write_json(OUT / "frozen.json", frozen)
    print("ranked", len(case_ids()), "cases,", len(METHODS), "methods")


if __name__ == "__main__":
    main()
