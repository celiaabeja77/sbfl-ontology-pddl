# 【這支程式在做什麼】產生錯誤 Domain，每個只改一行，並替每案選 2 條成功、2 條失敗的計畫。
# 改哪一行由程式隨機決定（種子固定），沒有人挑。
# 輸出：data/<domain>/cases/ 放錯誤 Domain 和計畫，data/<domain>/truth.json 放正確答案。
import copy
import itertools
import random
import shutil

from tools import (DATA, DOMAINS, HERE, TRACE_IDS, _typed, load_domain, read_plan, read_problem, replay,
                   save_domain, write_json)

# 每個 domain 各種錯誤要幾個
QUOTA = {"新增": 9, "刪除": 2, "替換": 9}
PARTS = [("precondition", False), ("effect", False), ("effect", True)]


# 這個型別的東西，可不可以放在需要那個型別的地方（沒有型別的 domain 都可以）
def type_ok(have, need, parent):
    while have is not None:
        if have == need:
            return True
        have = parent.get(have)
    return need in (None, "object")


# 一個動作可以寫的所有內容：每個 predicate 搭配動作的參數，參數不重複
def possible(act, preds, parent):
    for p, types in preds.items():
        for combo in itertools.permutations(act["params"], len(types)):
            if all(type_ok(t, need, parent) for (_, t), need in zip(combo, types)):
                yield (p,) + tuple(x for x, _ in combo)


# 列出所有「只改一行」的改法，依（動作, 部位）分組
def mutants(kind, head, actions):
    preds, parent = {}, {}
    for part in head:
        if part[0] == ":predicates":
            preds = {p[0]: [t for _, t in _typed(p[1:])] for p in part[1:]}
        if part[0] == ":types":
            pending, it = [], iter(part[1:])
            for tok in it:
                if tok == "-":
                    parent.update({c: t for t in [next(it)] for c in pending})
                    pending = []
                else:
                    pending.append(tok)
    for a, act in actions.items():
        for sec, neg in PARTS:
            rows, out = act[sec], []
            lits = {lit for _, lit in rows}  # 這一段已經有的內容，不再重複寫
            here = [i for i, (n, _) in enumerate(rows) if n == neg]
            new = [x for x in possible(act, preds, parent) if x not in lits]
            if kind == "新增":
                out = [(len(rows), x) for x in new]
            elif kind == "替換":
                out = [(i, x) for i in here for x in new]
            elif sec == "effect" and not neg:
                out = [(i, None) for i in here]
            if out:
                yield a, sec, neg, out


# 照著改法改出錯誤 Domain，同時回傳正解的編號
def apply(actions, kind, a, sec, neg, i, lit):
    new = copy.deepcopy(actions)
    rows = new[a][sec]
    if kind == "刪除":
        rows.pop(i)
        return new, f"{a}.add_effect_slot"
    rows[i:i + (kind == "替換")] = [(neg, lit)]
    return new, f"{a}.{sec}[{i + 1}]"


# 選計畫：照題號順序，取最前面的 2 條成功和 2 條失敗。湊不到就回傳 None
def pick(actions, pool):
    got = {True: [], False: []}
    for pid, plan, prob in pool:
        ok = replay(actions, plan, prob)[0]
        if len(got[ok]) < 2:
            got[ok].append(pid)
        if all(len(v) == 2 for v in got.values()):
            return got[True] + got[False]
    return None


def main():
    for d in DOMAINS:
        head, actions = load_domain(HERE / "domains" / f"{d}.pddl")
        pool = []
        for f in sorted((DATA / d / "plans").glob("*.plan")):
            plan, prob = read_plan(f), read_problem(DATA / d / "problems" / f"{f.stem}.pddl")
            if plan:
                assert replay(actions, plan, prob)[0], f"{d} {f.stem} 的計畫在正確 Domain 上應該要成功"
                pool.append((f.stem, plan, prob))
        shutil.rmtree(DATA / d / "cases", ignore_errors=True)
        shutil.rmtree(DATA / d / "traces", ignore_errors=True)
        inputs = DATA / d / "traces/inputs/problems/all"
        shutil.copytree(DATA / d / "problems", inputs)
        rng, truth, selection, tried = random.Random(f"faults-{d}"), {}, [], {}
        for kind, quota in QUOTA.items():
            groups = {(a, sec, neg): rng.sample(out, len(out)) for a, sec, neg, out in mutants(kind, head, actions)}
            n, tried[kind] = 0, 0
            # 先隨機選（動作, 部位），再從裡面隨機選一種改法，直到湊滿
            while n < quota and groups:
                key = rng.choice(sorted(groups))
                i, lit = groups[key].pop()
                if not groups[key]:
                    del groups[key]
                tried[kind] += 1
                new, gold = apply(actions, kind, *key, i, lit)
                # 改完某一段變空的不要；湊不到 2 成功 2 失敗的不要
                chosen = pick(new, pool) if all(x["precondition"] and x["effect"] for x in new.values()) else None
                if not chosen:
                    continue
                n += 1
                case = f"{d}-{len(truth) + 1:02d}"
                a, sec, neg = key
                old = actions[a][sec][i] if kind != "新增" else None
                truth[case] = {"type": kind, "gold": gold, "action": a, "section": sec,
                               "old": old, "new": (neg, lit) if lit else None}
                save_domain(DATA / d / "cases" / case / "domain.pddl", head, new)
                for tid, pid in zip(TRACE_IDS, chosen):
                    (DATA / d / "traces/by_domain" / case).mkdir(parents=True, exist_ok=True)
                    shutil.copy(DATA / d / "plans" / f"{pid}.plan", DATA / d / "traces/by_domain" / case / f"{tid}.plan")
                selection.append({"domain": case, "traces": [{"trace_id": t, "problem_id": f"all_{p}"}
                                                            for t, p in zip(TRACE_IDS, chosen)]})
        write_json(DATA / d / "traces/selection.json", {"domains": selection})
        write_json(DATA / d / "truth.json", truth)
        print(d, "計畫", len(pool), "案例", {k: sum(t["type"] == k for t in truth.values()) for k in QUOTA}, "試過", tried)


if __name__ == "__main__":
    main()
