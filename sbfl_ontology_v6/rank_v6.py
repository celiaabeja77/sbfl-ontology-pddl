# 【這支程式在做什麼】384 案重新排名：v5 照舊，再加上 v6。不讀任何正確答案。
# 草稿和 SBFL 直接用之前存好的，不重算。
#   v5      ：目前的方法（重排一次，確認和之前存的一模一樣）
#   v6_rule5：只有規則 5 把沒取到名字的詞當成不知道
#   v6      ：規則 2 和規則 5 都當成不知道（這一版的主要結果，跑之前就決定好）
import csv
import hashlib
import shutil

import v6_paths as P  # 一定要第一個 import
import clean_draft
import common as LC   # LOCM 規則版的讀檔工具（讀 Logistics）
import methods as M   # 之前的檢查和分數，全部照搬
import unknown_words
from pddl_io import read_domain_full, read_domain_signature, read_plan, read_problem
from rank_lines import rank
from tools_json import read_json, write_json

METHODS = {"v5": None, "v6_rule5": (True, False), "v6": (True, True)}
OTHERS = ("gripper", "ferry", "miconic", "blocks", "depot")


# 一案一案交出：(哪一組, domain, 案例, SBFL 排名檔, 草稿, 錯誤 Domain, 計畫, 題目, 之前存的 v5 排名)
def all_cases():
    for case in LC.case_ids():
        plans, problems, _, _ = LC.load_inputs(case)
        yield ("logistics", "logistics", case, P.P5.LOG_SBFL / case / "ranking_blind.csv",
               P.P5.LOG_DRAFT / case / "ontology_base.json", P.P5.LOG_DATA / case / "domain.pddl",
               plans, problems, P.V5_HOME / "results/logistics" / case / "ranking_v5.csv")
    for d in OTHERS:
        tr = P.P5.OTHER / "data" / d / "traces"
        for entry in read_json(tr / "selection.json")["domains"]:
            case = entry["domain"]
            pid = {t["trace_id"]: t["problem_id"].split("_", 1)[1] for t in entry["traces"]}
            yield ("old86", d, case, P.P5.OTHER / "results" / d / case / "ranking_blind.csv",
                   P.P5.OTHER / "results" / d / case / "ontology_base.json",
                   P.P5.OTHER / "data" / d / "cases" / case / "domain.pddl",
                   {t: read_plan(tr / "by_domain" / case / f"{t}.plan") for t in P.TRACE_IDS},
                   {t: read_problem(tr / "inputs/problems/all" / f"{pid[t]}.pddl") for t in P.TRACE_IDS},
                   P.V5_HOME / "results" / d / case / "ranking_v5.csv")
    for folder in sorted(p for p in P.FI.DATA.iterdir() if p.is_dir()):
        d, tr = folder.name, folder / "traces"
        for entry in read_json(tr / "selection.json")["domains"]:
            case = entry["domain"]
            yield ("fi268", d, case, P.FI.OUT / d / case / "ranking_blind.csv",
                   P.FI.OUT / d / case / "ontology_base.json", folder / "cases" / case / "domain.pddl",
                   {t: read_plan(tr / "by_domain" / case / f"{t}.plan") for t in P.TRACE_IDS},
                   {t: read_problem(tr / "inputs/problems/all" / f"{case}__{t}.pddl") for t in P.TRACE_IDS},
                   P.FI.OUT / d / case / "ranking_v5_drop.csv")


def do_case(group, d, case, sbfl, draft_path, dom_path, plans, problems, old_v5):
    out = P.OUT / group / d / case
    out.mkdir(parents=True, exist_ok=True)
    # SBFL 清單抄一份進來再讀，讀檔工具的暫存檔才不會寫到舊資料夾
    sbfl_dir = P.OUT / "_sbfl" / group / d
    (sbfl_dir / case).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(sbfl, sbfl_dir / case / "ranking_blind.csv")
    preds, params = read_domain_signature(dom_path)
    _, dom = read_domain_full(dom_path)
    draft = read_json(draft_path)
    pos, neg = M.load_rows(sbfl_dir, case, dom)
    flags, base, fixed = M.check(pos, draft, dom, plans, problems, preds, params)
    unknown = unknown_words.find(draft, plans, problems, preds)
    cleaned, _ = clean_draft.clean(draft)
    # 全部不跳過時，分數要和 v5 的規則 1～5 一樣（確認抄對了）
    assert unknown_words.reason(pos, cleaned, dom, unknown, False, False) == base["fixed"], case
    write_json(out / "unknown.json", {"不知道": sorted(unknown),
                                      "還是固定的": sorted(set(draft["static_predicates"]) - unknown)})
    frozen = {}
    for m, skip in METHODS.items():
        b = dict(base)
        if skip:
            b["fixed"] = unknown_words.reason(pos, cleaned, dom, unknown, *skip)
        result, score = M.ranking("v5_drop", pos, neg, flags, b, fixed)  # 排序方式和 v5 完全一樣
        path = out / f"ranking_{m}.csv"
        with open(path, "w", encoding="utf-8", newline="") as h:
            w = csv.writer(h)
            w.writerow(["assertion_id", "action", "literal", "ochiai", "位置錯誤", "其他可疑", "規則1～5分數",
                        "best_rank", "worst_rank", "expected_rank"])
            for r, best, worst in result:
                k = r["assertion_id"]
                w.writerow([k, r["action"], r["literal"], r["ochiai"], *score[k], best, worst, (best + worst) / 2])
        frozen[path.relative_to(P.OUT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        if m == "v5":
            old = {r["assertion_id"]: (int(r["best_rank"]), int(r["worst_rank"]))
                   for r in csv.DictReader(open(old_v5, encoding="utf-8"))}
            if old != {r["assertion_id"]: (x, y) for r, x, y in result}:
                raise SystemExit(f"v5 重排和之前不同：{d}/{case}")
    return frozen


def main():
    frozen, n = {}, 0
    for item in all_cases():
        frozen |= do_case(*item)
        n += 1
    write_json(P.OUT / "frozen.json", frozen)
    print(n, "案排完；v5 重排和之前存的名次全部一樣")


if __name__ == "__main__":
    main()
