# 【這支程式在做什麼】用論文自己的例子，確認 LOCM2 寫對了。不用任何考試題目。
# 【參考文獻】Cresswell & Gregory (2011) 的 Blocksworld 例子、Figure 4、Driverlog 例子。
import random
from itertools import combinations

import trial_paths  # noqa: F401
from locm2 import is_valid, run_locm2, select_sets

# 論文的編號：1 從積木上拿起 2 從桌上拿起 3 放到積木上 4 放到桌上 5 上面的被拿走 6 上面被放了東西
NUM = {("unstack", 1): 1, ("pick-up", 1): 2, ("stack", 1): 3, ("put-down", 1): 4, ("unstack", 2): 5, ("stack", 2): 6}


# 隨機玩積木，產生動作順序
def random_blocks(steps, seed):
    r, blocks = random.Random(seed), ["a", "b", "c", "d"]
    under, held, plan = {b: None for b in blocks}, None, []   # under＝底下是誰，None＝桌上
    while len(plan) < steps:
        clear = [b for b in blocks if b != held and b not in under.values()]
        if held is None:
            b = r.choice(clear)
            plan.append(("unstack", (b, under[b])) if under[b] else ("pick-up", (b,)))
            held = b
            under[b] = None
        else:
            c = r.choice(clear + [None])
            plan.append(("stack", (held, c)) if c else ("put-down", (held,)))
            under[held], held = c, None
    return plan


plan = random_blocks(400, 1)
locm = run_locm2([("T", plan)])
seqs = {}
for a, args in plan:
    for j, o in enumerate(args):
        seqs.setdefault(o, []).append(NUM[(a, j + 1)])
seqs, T = list(seqs.values()), [1, 2, 3, 4, 5, 6]
pairs = {x for s in seqs for x in zip(s, s[1:])}
valid = [set(c) for n in range(2, 6) for c in combinations(T, n) if is_valid(set(c), T, pairs, seqs)]
chosen, holes, unsolved = select_sets(T, seqs)
print("合格的組合：", valid)
print("洞：", holes, " 選出：", chosen, " 沒解的：", unsolved)
assert {frozenset(h) for h in holes} == {frozenset({1, 4}), frozenset({2, 3})}, "洞要和論文一樣"
assert sorted(map(sorted, valid)) == [[1, 2, 3, 4], [1, 3], [2, 4], [5, 6]], "合格的組合要和 Figure 4 一樣"
assert chosen == [{1, 2, 3, 4}] and not unsolved, "選出來的要和論文一樣"
print("積木例子：和論文一樣")

# Driverlog 的卡車：LOCM 分不出有沒有司機；{開車, 上車, 下車} 要能分成兩個狀態
T = ["drive", "board", "disembark", "load", "unload"]
r, seqs = random.Random(2), []
for _ in range(20):
    s, driver, n = [], False, 0
    for _ in range(60):
        c = r.choice(["drive", "disembark"] if driver and r.random() < .6 else ["board"] if not driver and r.random() < .6
                     else ["load", "unload"] if n else ["load"])
        driver = {"board": True, "disembark": False}.get(c, driver)
        n += {"load": 1, "unload": -1}.get(c, 0)
        s.append(c)
    seqs.append(s)
chosen, holes, unsolved = select_sets(T, seqs)
print("卡車：選出", chosen, " 沒解的：", unsolved)
assert {"drive", "board", "disembark"} in chosen
print("卡車例子：和論文一樣")
