# 【這支程式在做什麼】照三步改好的版本，重新排名。不讀正確答案。
#
# 第 1 步：型別錯誤排最前面
#   「類別」和「階層」說的是：這一格放錯種類的東西。這種錯一定只在那一行。
#   「唯一狀態」只能說「這個動作有問題」，會標好幾行，比較不精確。
#   所以排序改成先比型別錯誤，再比其他可疑，最後比規則 1～5 的分數。
# 第 2 步：加兩條新檢查（拿掉又加回、動到固定的事），並修好規則 2（new_rules.py）
# 第 3 步：規則鎖住後，跑 Logistics 30 案，也跑其他 5 個 domain 的 86 案
#
# 排完把每個排名檔的指紋存進 frozen.json，對答案時會檢查有沒有被改過。
import csv
import hashlib

import v3_paths as P  # 一定要第一個 import：設定好搜尋路徑
import clean_draft  # 上一版的改動二
import hierarchy  # 上一版的改動一
import locm_rules
import new_rules
import rerank
from pddl_io import read_domain_full, read_domain_signature, read_plan, read_problem
from rank_lines import rank  # LOCM 規則版的排名方法
from tools_json import read_json, write_json

TYPE_RULES = ("類別", "階層")
# (代號, 說明)。每種方法的分數怎麼算寫在 score_of() 裡
METHODS = ["sbfl", "base", "now", "prev", "step1", "step2", "all"]


# 每一行的分數。分數是好幾個數字，先比第一個，一樣再比第二個……
def score_of(method, k, flags, base):
    t = int(any(r in flags.get(k, {}) for r in TYPE_RULES))     # 型別錯誤
    any_old = int(bool({r: 1 for r in flags.get(k, {}) if r not in ("拿掉又加回", "動到固定的事")}))
    other_old = int("唯一狀態" in flags.get(k, {}))
    any_new = int(bool(flags.get(k)))
    other_new = int(any(r in flags.get(k, {}) for r in ("唯一狀態", "拿掉又加回", "動到固定的事")))
    locm_only = int(any(r in flags.get(k, {}) for r in ("類別", "唯一狀態")))
    return {"sbfl": (0, 0, 0),
            "base": (0, 0, base["orig"].get(k, 0)),                  # 規則 1～5
            "now": (0, locm_only, base["orig"].get(k, 0)),           # 現在最好的（LOCM 規則版）
            "prev": (0, any_old, base["clean"].get(k, 0)),           # 上一版（階層＋刪拿掉又加回）
            "step1": (t, other_old, base["clean"].get(k, 0)),        # 上一版＋第 1 步
            "step2": (0, any_new, base["fixed"].get(k, 0)),          # 上一版＋第 2 步
            "all": (t, other_new, base["fixed"].get(k, 0))}[method]  # 三步都做


# 一個案例：檢查、排名、存檔
def do_case(out, case, plans, problems, preds, params, draft, dom_path):
    _, dom = read_domain_full(dom_path)
    rows = rerank.load_candidates(case, dom)
    cleaned, _ = clean_draft.clean(draft)
    h = hierarchy.build(draft, plans, problems, preds)
    _, _, label = locm_rules.learn(draft)
    # 所有檢查的結果合在一起：{行: {規則: 理由}}
    flags = {k: dict(v) for k, v in locm_rules.violations(rows, draft, params).items()}
    for name, found in (("階層", hierarchy.violations(rows, draft, h, label)),
                        ("拿掉又加回", new_rules.delete_then_add(rows)),
                        ("動到固定的事", new_rules.touches_static(rows, draft, preds))):
        for k, why in found.items():
            flags.setdefault(k, {})[name] = why
    # 規則 1～5 的分數：原本的草稿、刪過的草稿、刪過的草稿＋修好規則 2
    count = lambda p: {k: len(v) for k, v in p.items()}  # noqa: E731
    base = {"orig": count(rerank.reason(rows, draft, dom, True)[0]),
            "clean": count(rerank.reason(rows, cleaned, dom, True)[0]),
            "fixed": count(new_rules.reason_fixed(rows, cleaned, dom, True))}
    write_json(out / "flags.json", [{"assertion_id": r["assertion_id"], "literal": r["literal"],
                                     "rules": flags[r["assertion_id"]]} for r in rows if r["assertion_id"] in flags])
    frozen = {}
    for m in METHODS:
        score = {r["assertion_id"]: score_of(m, r["assertion_id"], flags, base) for r in rows}
        path = out / f"ranking_{m}.csv"
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["assertion_id", "literal", "ochiai", "型別錯誤", "其他可疑", "規則1～5分數",
                        "best_rank", "worst_rank", "expected_rank", "理由"])
            for r, best, worst in rank(rows, True, score):
                k = r["assertion_id"]
                w.writerow([k, r["literal"], r["ochiai"], *score[k], best, worst, (best + worst) / 2,
                            "；".join(f"【{n}】{t}" for n, t in flags.get(k, {}).items())])
        frozen[str(path.relative_to(P.OUT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return frozen


def main():
    frozen = {}
    # ── Logistics 30 案 ──
    import common as LC  # LOCM 規則版的讀檔工具（讀 Logistics）
    rerank.SBFL = P.LOG_SBFL
    for case in LC.case_ids():
        plans, problems, preds, params = LC.load_inputs(case)
        draft = read_json(P.LOG_DRAFT / case / "ontology_base.json")
        frozen |= do_case(P.OUT / "logistics" / case, case, plans, problems, preds, params, draft,
                          P.LOG_DATA / case / "domain.pddl")
    print("logistics 排完", flush=True)
    # ── 其他 5 個 domain 的 86 案 ──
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
