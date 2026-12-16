# 【這支程式在做什麼】每個 domain 隨機產生 60 題（種子固定，每次結果都一樣）。
# 題目大小不一，這樣錯誤 Domain 才會有的題成功、有的題失敗。
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOMAINS = ["gripper", "ferry", "miconic", "blocks", "depot"]
N = 60


# 挑幾個東西當目標，至少一個
def some(rng, items):
    return rng.sample(items, rng.randint(1, len(items)))


def gripper(rng):
    rooms = [f"room{i}" for i in range(rng.randint(2, 4))]
    balls = [f"ball{i}" for i in range(rng.randint(1, 5))]
    init = [f"(room {r})" for r in rooms] + [f"(ball {b})" for b in balls]
    init += [f"({p} {g})" for g in ("left", "right") for p in ("gripper", "free")]
    init += [f"(at-robby {rng.choice(rooms)})"] + [f"(at {b} {rng.choice(rooms)})" for b in balls]
    goal = [f"(at {b} {rng.choice(rooms)})" for b in some(rng, balls)]
    return " ".join(rooms + balls + ["left", "right"]), init, goal


def ferry(rng):
    locs = [f"loc{i}" for i in range(rng.randint(2, 5))]
    cars = [f"car{i}" for i in range(rng.randint(1, 5))]
    init = [f"(location {x})" for x in locs] + [f"(car {c})" for c in cars] + ["(empty-ferry)"]
    init += [f"(not-eq {a} {b})" for a in locs for b in locs if a != b]
    init += [f"(at-ferry {rng.choice(locs)})"] + [f"(at {c} {rng.choice(locs)})" for c in cars]
    return " ".join(locs + cars), init, [f"(at {c} {rng.choice(locs)})" for c in some(rng, cars)]


def miconic(rng):
    floors = [f"f{i}" for i in range(rng.randint(2, 6))]
    people = [f"p{i}" for i in range(rng.randint(1, 4))]
    init = [f"(floor {f})" for f in floors] + [f"(passenger {p})" for p in people]
    init += [f"(above {floors[i]} {floors[j]})" for i in range(len(floors)) for j in range(i + 1, len(floors))]
    init += [f"(lift-at {rng.choice(floors)})"]
    for p in people:
        a, b = rng.sample(floors, 2)
        init += [f"(origin {p} {a})", f"(destin {p} {b})"]
    return " ".join(floors + people), init, [f"(served {p})" for p in some(rng, people)]


# 把東西隨機疊成幾堆
def piles(rng, items):
    items, out = rng.sample(items, len(items)), []
    for x in items:
        if out and rng.random() < 0.6:
            rng.choice(out).append(x)
        else:
            out.append([x])
    return out


def blocks(rng):
    bs = [f"b{i}" for i in range(rng.randint(3, 7))]
    init = ["(handempty)"]
    for pile in piles(rng, bs):
        init += [f"(ontable {pile[0]})", f"(clear {pile[-1]})"] + [f"(on {b} {a})" for a, b in zip(pile, pile[1:])]
    ons = []
    while not ons:
        ons = [f"(on {b} {a})" for pile in piles(rng, bs) for a, b in zip(pile, pile[1:])]
    return " ".join(bs), init, some(rng, ons)


def depot(rng):
    deps, dists = ([f"{k}{i}" for i in range(rng.randint(1, 2))] for k in ("depot", "distributor"))
    places = deps + dists
    trucks = [f"truck{i}" for i in range(rng.randint(1, 2))]
    crates = [f"crate{i}" for i in range(rng.randint(1, 4))]
    pallets, hoists = ([f"{k}{i}" for i in range(len(places))] for k in ("pallet", "hoist"))
    init = [f"(at {t} {rng.choice(places)})" for t in trucks]
    stack = {p: [pallets[i]] for i, p in enumerate(places)}
    for i, p in enumerate(places):
        init += [f"(at {pallets[i]} {p})", f"(at {hoists[i]} {p})", f"(available {hoists[i]})"]
    for c in crates:
        p = rng.choice(places)
        init += [f"(at {c} {p})", f"(on {c} {stack[p][-1]})"]
        stack[p].append(c)
    init += [f"(clear {s[-1]})" for s in stack.values()]
    # 目標：箱子隨機重新疊過，取其中幾個
    goal, stack = [], {p: [pallets[i]] for i, p in enumerate(places)}
    for c in rng.sample(crates, len(crates)):
        p = rng.choice(places)
        goal.append(f"(on {c} {stack[p][-1]})")
        stack[p].append(c)
    objs = " ".join(f"{' '.join(v)} - {k}" for k, v in (("depot", deps), ("distributor", dists), ("truck", trucks),
                                                      ("crate", crates), ("pallet", pallets), ("hoist", hoists)))
    return objs, init, some(rng, goal)


def main():
    for d in DOMAINS:
        out = HERE / "data" / d / "problems"
        out.mkdir(parents=True, exist_ok=True)
        for i in range(N):
            objs, init, goal = globals()[d](random.Random(f"{d}-{i}"))
            (out / f"p{i:02d}.pddl").write_text(
                f"(define (problem {d}-{i}) (:domain {d})\n (:objects {objs})\n (:init {' '.join(init)})\n"
                f" (:goal (and {' '.join(goal)})))\n", encoding="utf-8", newline="\n")
    print("problems ok")


if __name__ == "__main__":
    main()
