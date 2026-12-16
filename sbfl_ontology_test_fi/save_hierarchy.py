# 【這支程式在做什麼】把每一案的「類別上下層」存成 hierarchy.json，方便人看。
# 上下層在排名時就有算（hierarchy.py），只是當時沒有存檔。這支只是再算一次、存起來，
# 不動任何排名檔，也不讀正確答案。
#
# hierarchy.json 裡有：
#   describe  每一層有哪些類別、它們共同的「勾」（會出現在哪個詞的第幾格）、上一層是誰；最後是「是一種」
#   allowed   每個詞的每一格，可以放哪幾類東西（規則「階層」用它來檢查）
#   maybe     草稿沒把握的格子，可能也可以放的類別（這些格子不檢查）
import fi_paths as P
import hierarchy
import locm_rules
from pddl_io import read_domain_signature, read_plan, read_problem
from tools_json import read_json, write_json


def main():
    n = 0
    for dom_dir in sorted(p for p in P.DATA.iterdir() if p.is_dir()):
        d, tr = dom_dir.name, dom_dir / "traces"
        for entry in read_json(tr / "selection.json")["domains"]:
            case = entry["domain"]
            plans = {t: read_plan(tr / "by_domain" / case / f"{t}.plan") for t in P.TRACE_IDS}
            problems = {t: read_problem(tr / "inputs/problems/all" / f"{case}__{t}.pddl") for t in P.TRACE_IDS}
            preds, _ = read_domain_signature(dom_dir / "cases" / case / "domain.pddl")
            draft = read_json(P.OUT / d / case / "ontology_base.json")
            h = hierarchy.build(draft, plans, problems, preds)
            _, _, label = locm_rules.learn(draft)
            write_json(P.OUT / d / case / "hierarchy.json", {
                "describe": hierarchy.describe(h, label),
                "allowed": {f"{p}/{j + 1}": v for (p, j), v in sorted(h["allowed"].items())},
                "maybe": {f"{p}/{j + 1}": sorted(v) for (p, j), v in sorted(h["maybe"].items())}})
            n += 1
    print("存了", n, "案")


if __name__ == "__main__":
    main()
