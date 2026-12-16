# 【這支程式在做什麼】同一案建兩份草稿：LOCM（原本）和 LOCM2。不讀正確答案。
# 只換「學狀態機」這一步；取名字、固定的事、存成草稿，全部用原本的程式。
# 建完存指紋 frozen.json，對答案時會檢查草稿沒被改過。
import hashlib
from collections import defaultdict

import trial_paths as P
import ontology_build as B
from locm2 import run_locm2
from locm_patched import run_locm
import json

ORIGINAL_COLLECT = B.collect_occurrences


# 找出每個狀態出現過的時刻。照抄原本的 collect_occurrences，只改成一台一台狀態機做。
# 「第一次／最後一次」也改成只看這台狀態機管的位置：
#   例：底部那台不管「上面被放東西」，所以積木第一次被拿起之前，底部狀態都和一開始一樣。
def collect_by_machine(locm, plans):
    occ = defaultdict(list)
    stepobjs = {tid: [set(a) for _, a in plan] for tid, plan in plans}
    for m in locm["machines"]:
        for tid, plan in plans:
            first, last = {}, {}
            for i, (name, args) in enumerate(plan):
                for j, o in enumerate(args):
                    if (name, j + 1) in m["aps"]:
                        first.setdefault(o, i)
                        last[o] = i
            for i, (name, args) in enumerate(plan):
                for j, o in enumerate(args):
                    info = m["aps"].get((name, j + 1))
                    if info is None:
                        continue
                    for side in ("start", "end"):
                        idxs = [x for _, x in info[f"{side}_binding"]]
                        if any(x is None for x in idxs):
                            continue
                        edge = (side == "start" and first[o] == i) or (side == "end" and last[o] == i)
                        occ[(info["sort"], info[side])].append(
                            {"trace": tid, "step": i, "side": side, "objs": (o,) + tuple(args[x] for x in idxs),
                             "boundary": edge})
    return occ, stepobjs, dict(plans)


def build(case, use_locm2):
    B.run_locm = (lambda plans, patched: run_locm2(plans)) if use_locm2 else run_locm
    B.collect_occurrences = collect_by_machine if use_locm2 else ORIGINAL_COLLECT
    return B.build_case_full(case)


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    frozen = {}
    for d, folder in P.DATA.items():
        B.DATA, B.TR = folder / "cases", folder / "traces"
        sel = json.loads((B.TR / "selection.json").read_text(encoding="utf-8"))
        extra = 0
        for case in [x["domain"] for x in sel["domains"]]:
            out = P.OUT / d / case
            save(out / "draft_locm.json", build(case, False)["onto"])
            r = build(case, True)
            save(out / "draft_locm2.json", r["onto"])
            save(out / "locm2_analysis.json", r["locm"]["locm2_analysis"])
            extra += sum(len(a["extra_machines"]) for a in r["locm"]["locm2_analysis"])
            # 確認：這裡的 LOCM 草稿和之前存的一模一樣
            old = json.loads((P.OLD_DRAFT[d] / case / "ontology_base.json").read_text(encoding="utf-8"))
            assert old == json.loads((out / "draft_locm.json").read_text(encoding="utf-8")), f"{case} 和之前不同"
            for f in ("draft_locm.json", "draft_locm2.json"):
                frozen[f"{d}/{case}/{f}"] = hashlib.sha256((out / f).read_bytes()).hexdigest()
        print(d, "建完，LOCM 草稿和之前一樣；多加的狀態機共", extra, "台", flush=True)
    save(P.OUT / "frozen.json", frozen)


if __name__ == "__main__":
    main()
