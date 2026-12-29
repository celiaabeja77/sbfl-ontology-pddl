# 【這支程式在做什麼】把小試擴大到其他 domain：建草稿 → 排名 → 對答案，三支原本的程式照用，只換 domain 清單。
# 結果寫在 results_more/<domain>/，不動 results/（blocks、rovers 的小試結果）。
# 執行：python sbfl_ontology_locm2_trial/run_more.py barman [其他公平測試的 domain ...]
import sys

import trial_paths as P  # 一定要第一個 import（固定雜湊種子）
import build_drafts
import evaluate_rank
import rank_locm2

FI_TEST = P.ROOT / "sbfl_ontology_test_fi"


def main():
    doms = sys.argv[1:] or ["barman"]
    P.OUT = P.HERE / "results_more" / "_".join(doms)
    P.DATA.clear()
    P.OLD_DRAFT.clear()
    for d in doms:  # 目前只接公平測試（fault_injection）的 domain
        P.DATA[d] = FI_TEST / "data" / d
        P.OLD_DRAFT[d] = FI_TEST / "results" / d
        rank_locm2.OLD_SBFL[d] = FI_TEST / "results" / d
        rank_locm2.OLD_V5[d] = (FI_TEST / "results" / d, "ranking_v5_drop.csv")
        evaluate_rank.GOLD_FROM[d] = FI_TEST / "results" / "summary.json"
    build_drafts.main()
    rank_locm2.main()
    evaluate_rank.main()   # 排名全部存好之後才讀答案


if __name__ == "__main__":
    main()
