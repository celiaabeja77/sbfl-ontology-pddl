# 【這支程式在做什麼】LOCM2：讓同一個東西可以同時有好幾種狀態。
#
# 【參考文獻】Cresswell & Gregory (2011), Generalised Domain Model Acquisition from Action Traces, ICAPS.
#   照論文的 Definition 1、Definition 2、Procedure select_transition_sets 自己寫的（macq 沒有 LOCM2）。
#
# 【LOCM 的問題】一類東西只有一台狀態機。例如積木：
#   「疊在別的積木上／在桌上」（底部）和「上面是空的／被壓住」（頂部）是兩件事，
#   LOCM 混成一台，底部那件事就不見了。
# 【LOCM2 的做法】
#   ① 看每一類東西，哪些「位置」會接在一起出現（位置＝某動作的第幾個參數，例如 stack.1）
#   ② LOCM 合併狀態之後，會允許一些從來沒看過的接法，這叫「洞」
#      例：放到積木上（stack.1）之後，接著從桌上拿起（pick-up.1）→ 不可能，計畫裡也沒看過
#   ③ 對每個洞，找最小的一組位置，自己組成一台狀態機時不會有洞
#   ④ 原本那台全部位置的狀態機照樣留著
#   所以 LOCM2 ＝ 原本的 LOCM ＋ 幾台額外的小狀態機。沒有洞的類別，結果和 LOCM 一樣。
from collections import defaultdict
from itertools import combinations

import locm_patched
from locm_patched import LOCM, build_observations, run_locm
from macq.extract.locm import AP, StatePointers


# 每個物件依序經過哪些位置。回傳 {第幾類: {物件: [AP, ...]}}，和 macq 的 TS 同格式
def sequences(obs_trace, sorts):
    ts = defaultdict(dict)
    for obs in obs_trace:
        for j, o in enumerate(obs.action.objects):
            ts[sorts[o.name]].setdefault(o, []).append(AP(obs.action, pos=j + 1, sort=sorts[o.name]))
    return dict(ts)


def key(ap):
    return (ap.action.name, ap.pos)


# 把一個物件的順序，只留下這一組位置
def project(seq, subset):
    return [ap for ap in seq if key(ap) in subset]


# ════════ 組狀態機 ════════
# 每個位置先有自己的「前」「後」兩個狀態；a 後面接 b → a 的「後」和 b 的「前」是同一個狀態。
# pairs＝看過的接法。回傳 [{狀態編號}, ...] 和 {位置: (前的編號, 後的編號)}
def build_fsm(transitions, pairs):
    ptr = {t: (2 * i + 1, 2 * i + 2) for i, t in enumerate(transitions)}
    sets = [{n} for t in transitions for n in ptr[t]]
    for a, b in pairs:
        x = next(s for s in sets if ptr[a][1] in s)
        y = next(s for s in sets if ptr[b][0] in s)
        if x is not y:
            x |= y
            sets = [s for s in sets if s is not y]
    return sets, ptr


# ════════ 找洞 ════════
# 洞＝合併狀態之後變成允許、但計畫裡從來沒看過的接法
def find_holes(transitions, pairs):
    sets, ptr = build_fsm(transitions, pairs)
    where = {n: i for i, s in enumerate(sets) for n in s}
    return [(a, b) for a in transitions for b in transitions
            if where[ptr[a][1]] == where[ptr[b][0]] and (a, b) not in pairs]


# ════════ 一組位置合不合格（Definition 2）════════
# 條件 1：自己組成狀態機時沒有洞（Definition 1 的 well-formed）
# 條件 2：和計畫對得上。把每個物件的順序只留這一組位置，接在一起的兩個都要是看過的接法
#   【自己的設計】論文只寫「用範例檢查，例如不能有走不下去的地方」，沒有寫細節，這是我們的解讀。
#   用論文 Figure 4 的積木例子確認過，合格的組合和論文畫的一樣（見 test_locm2.py）。
def is_valid(subset, transitions, pairs, seqs):
    ts = [t for t in transitions if t in subset]
    inside = {(a, b) for a, b in pairs if a in subset and b in subset}
    if find_holes(ts, inside):
        return False
    for seq in seqs:
        p = [t for t in seq if t in subset]
        if any(x not in inside for x in zip(p, p[1:])):
            return False
    return True


# ════════ 選出要多加哪幾組位置（Procedure select_transition_sets）════════
# 回傳 (多加的組合, 洞, 找不到解的洞)。全部位置那一台由原本的 LOCM 負責，不放在這裡。
def select_sets(transitions, seqs):
    pairs = {x for s in seqs for x in zip(s, s[1:])}
    holes = find_holes(transitions, pairs)
    chosen, unsolved = [], []
    for h in holes:
        need = set(h)
        if any(need <= s for s in chosen):
            continue
        # 從小到大試，第一個合格的就是最小的
        rest = [t for t in transitions if t not in need]
        found = next((need | set(extra) for n in range(len(rest)) for extra in combinations(rest, n)
                      if is_valid(need | set(extra), transitions, pairs, seqs)), None)
        if found is None:
            unsolved.append(h)      # 論文：找不到就算了，只用原本那一台
        elif found not in chosen:
            chosen.append(found)
    # 被別組完全包住的就不要了
    chosen = [s for s in chosen if not any(s < t for t in chosen)]
    return chosen, holes, unsolved


# ════════ 執行 LOCM2 ════════
# 回傳的格式和 run_locm 一樣，多了：
#   machines       ：每台狀態機（0 號是原本的 LOCM）。{"sort", "transitions", "states", "aps"}
#   locm2_analysis ：每一類有幾個洞、多加了哪幾組（給報告看）
def run_locm2(plans):
    locm = run_locm(plans, patched=True)     # 原本的 LOCM，一個字都沒改
    obs_trace = build_observations(plans)[0][0]
    sorts = locm["sorts"]
    ts = sequences(obs_trace, sorts)
    machines = [{"sort": None, "aps": locm["aps"]}]
    analysis = []
    next_state = defaultdict(int)
    for s, n in locm["states"]:
        next_state[s] = max(next_state[s], n + 1)
    for sort in sorted(ts):
        seqs = [[key(a) for a in seq] for seq in ts[sort].values()]
        transitions = list(dict.fromkeys(t for s in seqs for t in s))
        chosen, holes, unsolved = select_sets(transitions, seqs)
        name = lambda t: f"{t[0]}.{t[1]}"  # noqa: E731
        analysis.append({"sort": sort, "transitions": [name(t) for t in transitions],
                         "holes": [[name(a), name(b)] for a, b in holes],
                         "unsolved": [[name(a), name(b)] for a, b in unsolved],
                         "extra_machines": [sorted(name(t) for t in s) for s in chosen]})
        for subset in chosen:
            m = one_machine(sort, subset, transitions, ts[sort], sorts, next_state[sort], locm["conflicts"])
            next_state[sort] += len(m["states"])
            machines.append(m)
            locm["states"].update(m["states"])
            for action, sch in m["schemas"].items():
                for part in ("pre", "add", "del"):
                    locm["schemas"][action][part] += sch[part]
    locm["machines"] = machines
    locm["locm2_analysis"] = analysis
    return locm


# 一台小狀態機：組狀態 → 猜參數 → 寫成前提和效果。
# 猜參數直接用 macq 的 _step3～_step5；論文說這部分和 LOCM 相同。
# 後半段（參數對應、前提和效果）照抄 locm_patched.run_locm 的 ④⑤，只是改成一台一台做。
def one_machine(sort, subset, transitions, seqs, sorts, offset, conflicts):
    trans = [t for t in transitions if t in subset]
    proj = {o: p for o, seq in seqs.items() if (p := project(seq, subset))}
    pairs = list(dict.fromkeys((key(a), key(b)) for p in proj.values() for a, b in zip(p, p[1:])))
    sets, ptr = build_fsm(trans, pairs)
    by_key = {key(a): a for p in proj.values() for a in p}
    G = sort
    TS, OS = {G: proj}, {G: sets}
    pointers = {G: {by_key[t]: StatePointers(*ptr[t]) for t in trans}}
    HS = LOCM._step3(TS, pointers, OS, sorts)
    bindings = LOCM._step5(HS, LOCM._step4(HS))

    params = defaultdict(dict)
    for state, bs in bindings.get(G, {}).items():
        for k in sorted({b.param for b in bs}):
            hyps = [b.hypothesis for b in bs if b.param == k]
            params[state][k] = (min(h.G_ for h in hyps), hyps)

    def binding_for(state, ap, side):
        res = []
        for k, (_, hyps) in params.get(state, {}).items():
            idx = {h.l_ for h in hyps if side == "start" and h.C == ap} | \
                  {h.k_ for h in hyps if side == "end" and h.B == ap}
            if len(idx) > 1:
                conflicts.append({"ap": repr(ap), "state": state + offset, "key": k, "candidates": sorted(idx)})
            res.append((k, next(iter(idx)) - 1 if len(idx) == 1 else None))
        return res

    states = {(sort, s + offset): {k: v[0] for k, v in params.get(s, {}).items()} for s in range(len(sets))}
    aps, schemas = {}, {}
    for t in trans:
        ap = by_key[t]
        st, en = LOCM._pointer_to_set(sets, *ptr[t])
        sb, eb = binding_for(st, ap, "start"), binding_for(en, ap, "end")
        action, pos0 = t[0], t[1] - 1
        aps[t] = {"sort": sort, "start": st + offset, "end": en + offset, "start_binding": sb, "end_binding": eb}
        start = {"state": (sort, st + offset), "args": (pos0,) + tuple(i for _, i in sb), "pos": t[1], "role": "start"}
        end = {"state": (sort, en + offset), "args": (pos0,) + tuple(i for _, i in eb), "pos": t[1], "role": "end"}
        sch = schemas.setdefault(action, {"pre": [], "add": [], "del": []})
        sch["pre"].append(start)
        if st != en or [i for _, i in sb] != [i for _, i in eb]:
            sch["del"].append(start)
            sch["add"].append(end)
    return {"sort": sort, "transitions": trans, "states": states, "aps": aps, "schemas": schemas}
