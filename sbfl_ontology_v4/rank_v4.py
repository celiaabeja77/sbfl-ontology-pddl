# 【這支程式在做什麼】在 v3 上加新檢查「狀態」，重新排名。不讀正確答案。
#
# 分數（先比第一個，一樣再比第二個……）：
#   1. 位置錯誤：類別、階層（種類不同的格子）＋狀態（種類一樣的格子，這一版新加的）
#   2. 其他可疑：唯一狀態、拿掉又加回、動到固定的事
#   3. 規則 1～5（修好規則 2、刪過拿掉又加回的草稿）
# v3 的方法也重排一次，確認和 v3 的結果一樣。
import csv
import hashlib

import v4_paths as P  # 一定要第一個 import
import clean_draft
import hierarchy
import locm_rules
import new_rules
import rerank
import state_check
from pddl_io import read_domain_full, read_domain_signature, read_plan, read_problem
from rank_lines import rank
from tools_json import read_json, write_json

OTHER_RULES = ("唯一狀態", "拿掉又加回", "動到固定的事")
# 代號 → 第一層算哪些規則
METHODS = {"v3": ("類別", "階層"), "v4": ("類別", "階層", "狀態")}


def do_case(out, case, plans, problems, preds, params, draft, dom_path):
    _, dom = read_domain_full(dom_path)
    rows = rerank.load_candidates(case, dom)
    cleaned, _ = clean_draft.clean(draft)
    h = hierarchy.build(draft, plans, problems, preds)
    _, _, label = locm_rules.learn(draft)
    flags = {k: dict(v) for k, v in locm_rules.violations(rows, draft, params).items()}
    for name, found in (("階層", hierarchy.violations(rows, draft, h, label)),
                        ("拿掉又加回", new_rules.delete_then_add(rows)),
                        ("動到固定的事", new_rules.touches_static(rows, draft, preds)),
                        ("狀態", state_check.violations(rows, draft))):
        for k, why in found.items():
            flags.setdefault(k, {})[name] = why
    base = {k: len(v) for k, v in new_rules.reason_fixed(rows, cleaned, dom, True).items()}
    write_json(out / "flags.json", [{"assertion_id": r["assertion_id"], "literal": r["literal"],
                                     "rules": flags[r["assertion_id"]]} for r in rows if r["assertion_id"] in flags])
    frozen = {}
    for m, first in METHODS.items():
        f = lambda k, names: int(any(n in flags.get(k, {}) for n in names))  # noqa: E731
        score = {r["assertion_id"]: (f(r["assertion_id"], first), f(r["assertion_id"], OTHER_RULES),
                                     base.get(r["assertion_id"], 0)) for r in rows}
        path = out / f"ranking_{m}.csv"
        with open(path, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["assertion_id", "literal", "ochiai", "位置錯誤", "其他可疑", "規則1～5分數",
                        "best_rank", "worst_rank", "expected_rank", "理由"])
            for r, best, worst in rank(rows, True, score):
                k = r["assertion_id"]
                w.writerow([k, r["literal"], r["ochiai"], *score[k], best, worst, (best + worst) / 2,
                            "；".join(f"【{n}】{t}" for n, t in flags.get(k, {}).items())])
        frozen[str(path.relative_to(P.OUT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return frozen


def main():
    frozen = {}
    import common as LC  # LOCM 規則版的讀檔工具（讀 Logistics）
    rerank.SBFL = P.LOG_SBFL
    for case in LC.case_ids():
        plans, problems, preds, params = LC.load_inputs(case)
        draft = read_json(P.LOG_DRAFT / case / "ontology_base.json")
        frozen |= do_case(P.OUT / "logistics" / case, case, plans, problems, preds, params, draft,
                          P.LOG_DATA / case / "domain.pddl")
    print("logistics 排完", flush=True)
    for d in P.DOMAINS:
        tr = P.OTHER / "data" / d / "traces"
        rerank.SBFL = P.OTHER / "results" / d
        for entry in read_json(tr / "selection.json")["domains"]:
            case = entry["domain"]
            pid = {t["trace_id"]: t["problem_id"].split("_", 1)[1] for t in entry["traces"]}
            plans = {t: read_plan(tr / "by_domain" / case / f"{t}.plan") for t in P.TRACE_IDS}
            problems = {t: read_problem(tr / "inputs/problems/all" / f"{pid[t]}.pddl") for t in P.TRACE_IDS}
            path = P.OTHER / "data" / d / "cases" / case / "domain.pddl"
            preds, params = read_domain_signature(path)
            draft = read_json(P.OTHER / "results" / d / case / "ontology_base.json")
            frozen |= do_case(P.OUT / d / case, case, plans, problems, preds, params, draft, path)
        print(d, "排完", flush=True)
    write_json(P.OUT / "frozen.json", frozen)


if __name__ == "__main__":
    main()
