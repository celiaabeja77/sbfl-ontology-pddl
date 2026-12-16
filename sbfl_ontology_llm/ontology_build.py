"""不使用 LLM 的 Ontology 建構（每個案例學一次，學完固定）。

建構只讀：
  - by_domain/Hxx/{S1,S2,F1,F2}.plan（動作序列，整條計畫）
  - selection.json（只取 trace_id -> problem_id 對應）
  - inputs/problems/{train,test}/problemN.pddl（:objects / :init / :goal）
  - Hxx/domain.pddl 的 :predicates 與各動作名稱、:parameters（read_domain_signature 不回傳 pre/effect）
不讀：*.trace.json、reference/domain.pddl、evaluation/case_manifest.json、錯誤 Domain 的 pre/effect。

（複製自本研究先前的 nollm/build.py，改為只產生計畫書 4.4 的單一版本，並記錄每條約束的支持計畫。）
"""
# 【這支程式在做什麼】從每案 4 條範例計畫學出 Ontology 草稿（完全不用 LLM）。
#   第 1 步  用 LOCM 學狀態機                     → locm_patched.py
#   第 3 步  替狀態找 predicate 名字               → name_states
#   第 2 步  學靜態前提（每次執行都成立的固定事實）  → static_preconditions
# 實際順序是 1 → 3 → 2：要先知道哪些 predicate 被拿去命名，剩下的才可能是靜態的。
# 結果存成 results/Hxx/ontology_base.json，這就是「非 LLM（基準）」的草稿。
import itertools
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paths import DATA, RES, TR, ensure_hash_seed  # noqa: E402

ensure_hash_seed()  # LOCM 的未命名狀態參數順序依賴雜湊種子；固定為 0

from pddl_io import read_domain_signature, read_plan, read_problem  # noqa: E402
from locm_patched import PATCH_NOTE, run_locm  # noqa: E402

# 每案 4 條計畫：S1、S2 是成功的測試，F1、F2 是失敗的測試
TRACE_IDS = ["S1", "S2", "F1", "F2"]
# 決定不了名字的狀態，一律標成這個
UNNAMED = "未命名"


# ---------------------------------------------------------------- 輸入
# 讀取一個案例的所有輸入：4 條計畫、對應的 problem、詞彙。
def load_case_inputs(case):
    sel = json.loads((TR / "selection.json").read_text(encoding="utf-8"))
    # 找到這個案例，查出 4 條計畫各自對應哪個 problem
    entry = next(d for d in sel["domains"] if d["domain"] == case)
    pid = {t["trace_id"]: t["problem_id"] for t in entry["traces"]}
    plans, problems = [], {}
    for tid in TRACE_IDS:
        plans.append((tid, read_plan(TR / "by_domain" / case / f"{tid}.plan")))
        # problem 編號的前半是 train 或 test，後半是檔名
        split, name = pid[tid].split("_", 1)
        problems[tid] = read_problem(TR / "inputs" / "problems" / split / f"{name}.pddl")
    # 只讀名稱和參數；錯誤 Domain 的前提和效果不會被讀進來
    preds, act_params = read_domain_signature(DATA / case / "domain.pddl")
    return plans, problems, preds, act_params, pid


# ---------------------------------------------------------------- 第 3 步：命名
# 找出每個狀態在計畫裡出現過的所有時刻。
# 例：包裹 p1 在第 3 步之前「在某地」，第 3 步之後「在車上」，就記成兩筆。
def collect_occurrences(locm, plans):
    """每個 (sort,state) 的出現：物件在某步之前（start）或之後（end）處於該狀態。"""
    occ = defaultdict(list)
    # by_trace：計畫編號 → 動作序列；stepobjs：每一步用到哪些物件
    by_trace = {tid: plan for tid, plan in plans}
    stepobjs = {tid: [set(a) for _, a in plan] for tid, plan in plans}
    for tid, plan in plans:
        # 記下每個物件第一次、最後一次出現在哪一步
        first, last = {}, {}
        for i, (_, args) in enumerate(plan):
            for o in args:
                first.setdefault(o, i)
                last[o] = i
        for i, (name, args) in enumerate(plan):
            for j, o in enumerate(args):
                # 查 LOCM：這個參數屬於哪一類、動作前後各是什麼狀態
                info = locm["aps"].get((name, j + 1))
                if info is None:
                    continue
                # start＝動作前，end＝動作後
                for side in ("start", "end"):
                    st = (info["sort"], info[side])
                    idxs = [i2 for _, i2 in info[f"{side}_binding"]]
                    # 參數對應不明 → 這次不採計
                    if any(x is None for x in idxs):
                        continue
                    # 這個狀態牽涉到的物件：被追蹤的物件＋狀態的參數
                    objs = (o,) + tuple(args[x] for x in idxs)
                    # boundary：是不是在物件第一次出現之前、或最後一次出現之後
                    boundary = (side == "start" and first[o] == i) or (side == "end" and last[o] == i)
                    occ[st].append({"trace": tid, "step": i, "side": side, "objs": objs,
                                    "boundary": boundary})
    return occ, stepobjs, by_trace


# 判斷某個事實在某一刻是真（True）、假（False）、還是不知道（None）。
# 因為看不到中間狀態，只能靠初始狀態和目標推：
#   例：p1 和 l10 還沒一起出現在任何動作之前，(at p1 l10) 的真假一定和初始狀態相同。
def known_value(fact, objs, o, stepobjs, problems):
    """回傳 True/False/None。before：之前沒有動作同時用到全部物件 -> 等於 init；
    after：之後沒有動作同時用到全部物件且事實在 goal -> True。"""
    need = set(objs)
    tid, i = o["trace"], o["step"]
    so = stepobjs[tid]
    # 動作前：這些物件之前沒有一起被用過 → 和初始狀態相同；否則不知道
    if o["side"] == "start":
        if not any(need <= so[k] for k in range(i)):
            return fact in problems[tid]["init"]
        return None
    # 動作後：這些物件之後不再一起被用到，而且事實在目標裡 → 一定成立
    if not any(need <= so[k] for k in range(i + 1, len(so))) and fact in problems[tid]["goal"]:
        return True
    return None


# 替 LOCM 學到的狀態找 predicate 名字（不用 LLM）。分四步：
#   ① 投票    看哪個 predicate 和已知事實最吻合
#   ② 刪去法  投票沒結果時，看是不是只剩一個可能
#   ③ 排順序  決定 predicate 的參數順序
#   ④ 貼標籤  已命名／不確定／未命名
def name_states(locm, plans, problems, preds):
    occ, stepobjs, _ = collect_occurrences(locm, plans)
    states = locm["states"]
    result = {}
    # ① 投票：每個狀態逐一試過所有可能的 predicate
    for st, params in states.items():
        # 需要的參數個數＝被追蹤的物件＋狀態的參數
        n = 1 + len(params)
        votes = {}
        for pred, ar in preds.items():
            # 參數個數不合 → 不可能是它
            if ar != n:
                continue
            for perm in itertools.permutations(range(n)):
                # t＝這個事實成立的次數，f＝不成立的次數
                t = f = 0
                for o in occ.get(st, []):
                    fact = (pred,) + tuple(o["objs"][p] for p in perm)
                    v = known_value(fact, o["objs"], o, stepobjs, problems)
                    if v is True:
                        t += 1
                    elif v is False:
                        f += 1
                votes[(pred, perm)] = (t, f)
        appears_boundary = any(o["boundary"] for o in occ.get(st, []))
        result[st] = {"arity": n, "params": params, "votes": votes, "boundary": appears_boundary,
                      "n_occ": len(occ.get(st, []))}

    # 投票：候選需 true>0 且 false==0；取 true 最多；不同 predicate 平手 -> 未命名
    for st, r in result.items():
        # 只留下「至少成立一次、從來沒有不成立」的候選
        ok = {k: v for k, v in r["votes"].items() if v[0] > 0 and v[1] == 0}
        r.update(name=None, perms=[], method=None, status=UNNAMED)
        if not ok:
            continue
        best = max(v[0] for v in ok.values())
        top = [k for k, v in ok.items() if v[0] == best]
        top_preds = sorted({k[0] for k in top})
        # 兩個以上的 predicate 同票 → 分不出來，維持未命名（例如 airport 和 location 都是 12 比 0）
        if len(top_preds) > 1:
            r["method"] = "投票平手"
            r["tie"] = top_preds
            continue
        # 只剩一個 → 就用它命名
        r["name"] = top_preds[0]
        r["perms"] = [k[1] for k in top]
        r["method"] = "投票"

    # 刪去法：從沒出現在任何 init/goal 時刻的狀態，若詞彙中剛好只有一個元數相符、
    # 且從沒出現在任何 init/goal 的 predicate，就用它命名。
    # ② 刪去法：先收集所有在初始狀態或目標出現過的 predicate
    seen_preds = set()
    for p in problems.values():
        seen_preds |= {f[0] for f in p["init"]} | {f[0] for f in p["goal"]}
    for st, r in result.items():
        if r["name"] is not None or r["boundary"] or r["n_occ"] == 0:
            continue
        # 剩下沒出現過、參數個數又符合的；剛好一個就是它（例如 in，也就是「在車上」）
        cands = [p for p, ar in preds.items() if ar == r["arity"] and p not in seen_preds]
        if len(cands) == 1:
            r["name"] = cands[0]
            r["perms"] = list(itertools.permutations(range(r["arity"])))
            r["method"] = "刪去法"
        elif cands:
            r["elim_candidates"] = cands

    # 參數順序：被追蹤物件放在和它（同 sort）其他已命名、順序已定狀態相同的位置
    # ③ 排順序：看同一類物件的其他狀態，被追蹤的物件都放在第幾個參數
    def tracked_positions(sort):
        pos = set()
        for st2, r2 in result.items():
            if st2[0] == sort and r2["name"] and len(r2["perms"]) == 1:
                pos.add(r2["perms"][0].index(0))
        return pos

    for _ in range(2):  # 第二輪讓剛定好順序的狀態也能提供位置
        for st, r in result.items():
            if r["name"] is None or len(r["perms"]) <= 1:
                continue
            pos = tracked_positions(st[0])
            if len(pos) == 1:
                p = next(iter(pos))
                keep = [perm for perm in r["perms"] if perm.index(0) == p]
                if keep:
                    r["perms"] = keep
                    r["order_rule"] = f"被追蹤物件放第 {p} 位（同 sort 其他已命名狀態）"
    for st, r in result.items():
        # ④ 貼標籤
        if r["name"] is None:
            r["status"] = UNNAMED
        elif len(r["perms"]) == 1:
            r["status"] = "已命名"
        else:
            r["status"] = "不確定"
    return result


# ---------------------------------------------------------------- 第 2 步：靜態前提
# 學靜態前提：某個動作「每一次執行」時都成立的固定事實，就當成它的前提。
# 例：fly-airplane 每次的目的地都是機場 → 學到 (airport ?loc-to)。
# 回傳：req＝學到的前提，refuted＝試過但被淘汰的條件。
# 缺點：有些條件只是剛好每次都成立（巧合），這裡分不出來，所以後面才有 LLM-B。
def static_preconditions(plans, problems, act_params, static_preds, preds):
    req, refuted = defaultdict(list), defaultdict(list)
    # 收集每個動作的所有執行紀錄
    execs = defaultdict(list)  # action -> [(tid, args)]
    for tid, plan in plans:
        for name, args in plan:
            execs[name].append((tid, args))
    for a, ex in execs.items():
        n = len(act_params.get(a, ex[0][1]))
        plans_with = sorted({tid for tid, _ in ex})
        # 每個靜態 predicate、每種參數搭配都試一遍
        for p in sorted(static_preds):
            m = preds[p]
            for idx in itertools.product(range(n), repeat=m):
                # 找出哪些計畫裡這個條件不成立
                bad = sorted({tid for tid, args in ex
                              if (p,) + tuple(args[i] for i in idx) not in problems[tid]["init"]})
                entry = {"predicate": p, "args_idx": list(idx)}
                # 每一次都成立 → 當成前提
                if not bad:
                    entry.update(support=len(plans_with), support_plans=plans_with, executions=len(ex))
                    req[a].append(entry)
                else:
                    # 只要有一次不成立 → 淘汰
                    entry.update(violated_in_plans=len(bad))
                    refuted[a].append(entry)
    return req, refuted


# ---------------------------------------------------------------- 轉成 Ontology
# 統計每個動作出現在哪幾條計畫（之後重排時，支持的計畫越多、分數越高）
def plan_support(plans):
    sup = defaultdict(set)
    for tid, plan in plans:
        for name, _ in plan:
            sup[name].add(tid)
    return {a: sorted(s) for a, s in sup.items()}


# 把前面的結果整理成一份 Ontology（存成 JSON）。
# 每個動作有三欄：requires（前提）、adds（新增效果）、deletes（刪除效果）。
def to_ontology(case, config, locm, naming, statics, refuted, static_preds, plans, act_params, preds):
    sup = plan_support(plans)
    actions = {}
    for a, sch in sorted(locm["schemas"].items()):
        params = act_params.get(a, [f"?x{i}" for i in range(sch["arity"])])
        ent = {"parameters": params, "requires": [], "adds": [], "deletes": []}
        for sec, key in (("pre", "requires"), ("add", "adds"), ("del", "deletes")):
            seen = {}
            # (A) LOCM 學到的條目
            for lit in sch[sec]:
                st, args = lit["state"], lit["args"]
                sid = f"sort{st[0]}_state{st[1]}"
                r = naming.get(st) if naming else None
                tracked = args[0]
                # 狀態有名字 → 用 predicate 的名字；順序還不確定時，每種順序都列出來
                if r and r["name"]:
                    alts = [[args[p] for p in perm] for perm in r["perms"]]
                    pred, status = r["name"], r["status"]
                elif naming:
                    alts = [list(args)]
                    # 狀態沒有名字 → 標成「未命名」，之後的規則不會用到它
                    pred, status = f"{UNNAMED}:{sid}", UNNAMED
                else:
                    alts = [list(args)]
                    pred, status = sid, "匿名(只有第1步)"
                if any(i is None for i in args):
                    status = "參數缺失"  # LOCM 對此 (動作,位置) 沒有可用的參數綁定假設
                k = (pred, tuple(tuple(x) for x in alts))
                # 完全相同的條目只留一條
                if k in seen:
                    continue
                e = {"predicate": pred, "state": sid, "tracked_idx": tracked,
                     "alternatives_idx": alts,
                     "alternatives": [[params[i] if i is not None and i < len(params) else "?" for i in alt]
                                      for alt in alts],
                     "status": status, "source": "LOCM", "support": len(sup.get(a, [])),
                     "support_plans": sup.get(a, [])}
                seen[k] = e
                ent[key].append(e)
        # (B) 靜態前提，加進 requires
        for s in statics.get(a, []):
            ent["requires"].append({
                "predicate": s["predicate"], "tracked_idx": None,
                "alternatives_idx": [s["args_idx"]],
                "alternatives": [[params[i] for i in s["args_idx"]]],
                "status": "靜態", "source": "初始狀態交集",
                "support": s["support"], "support_plans": s["support_plans"],
                "executions": s["executions"]})
        # (C) 被淘汰的靜態條件也留紀錄，方便檢查
        ent["static_refuted"] = [{"predicate": s["predicate"], "args_idx": s["args_idx"],
                                  "args": [params[i] for i in s["args_idx"]],
                                  "violated_in_plans": s["violated_in_plans"]}
                                 for s in refuted.get(a, [])]
        actions[a] = ent

    # 整理所有狀態的命名結果：名字、用什麼方法命名、得票數
    sort_states = defaultdict(list)
    state_list = []
    for st, info in sorted(locm["states"].items()):
        r = naming.get(st) if naming else None
        rec = {"id": f"sort{st[0]}_state{st[1]}", "sort": st[0],
               "param_sorts": [info[k] for k in sorted(info)]}
        if r:
            rec.update(name=r["name"], status=r["status"], method=r["method"],
                       perms=[list(p) for p in r["perms"]],
                       top_votes=sorted([[k[0], list(k[1]), v[0], v[1]] for k, v in r["votes"].items()
                                         if v[0] > 0], key=lambda x: -x[2])[:5])
            for k in ("tie", "elim_candidates", "order_rule"):
                if k in r:
                    rec[k] = r[k]
            if r["name"]:
                for perm in r["perms"]:
                    sort_states[st[0]].append({"predicate": r["name"], "tracked_pos": perm.index(0),
                                               "state": rec["id"]})
        state_list.append(rec)

    # 每個動作參數的 sort
    param_sorts = {}
    for (a, pos), info in locm["aps"].items():
        param_sorts.setdefault(a, {})[pos - 1] = info["sort"]

    # 組成最後要存檔的內容
    return {
        "case": case, "config": config,
        "frozen": True,
        "inputs_used": ["4 條計畫動作序列", "problem :objects/:init/:goal",
                        "錯誤 Domain 的 :predicates 與動作名稱/:parameters"],
        "static_predicates": sorted(static_preds),
        "learned_state_predicates": sorted({s["predicate"] for v in sort_states.values() for s in v}),
        "states": state_list,
        "sort_states": {str(k): v for k, v in sort_states.items()},
        "action_param_sorts": {a: {str(k): v for k, v in d.items()} for a, d in param_sorts.items()},
        "actions": actions,
        "locm_conflicts": locm["conflicts"],
        "zero_object_states": locm["zero_object_states"],
    }


# 【主函式】一個案例的完整建構流程。
def build_case_full(case):
    """計畫書 4.4：LOCM（第 1 步）→ 命名（第 3 步）→ 初始狀態交集（第 2 步）。
    靜態候選 = 沒被任何 LOCM 狀態用來命名、且沒出現在 4 個 problem 任何 goal 的 predicate。
    回傳 Ontology 與中間結果（LLM 補充模組用：完整投票表、LOCM 狀態與出現位置）。"""
    plans, problems, preds, act_params, pid = load_case_inputs(case)
    # 第 1 步：LOCM 學狀態機
    locm = run_locm(plans, patched=True)
    # 第 3 步：替狀態命名
    naming = name_states(locm, plans, problems, preds)
    # 第 2 步：靜態 predicate＝全部 − 已用來命名的 − 出現在目標裡的
    learned = {r["name"] for r in naming.values() if r["name"]}
    goal_preds = {f[0] for p in problems.values() for f in p["goal"]}
    static = set(preds) - learned - goal_preds
    st, rf = static_preconditions(plans, problems, act_params, static, preds)
    onto = to_ontology(case, "plan_4.4", locm, naming, st, rf, static, plans, act_params, preds)
    onto["goal_predicates_treated_dynamic"] = sorted(goal_preds)
    onto["plan_ids"] = pid
    return {"onto": onto, "plans": plans, "problems": problems, "preds": preds, "act_params": act_params,
            "locm": locm, "naming": naming}


# 建構一個案例並存檔。
def build_case(case, outdir):
    onto = build_case_full(case)["onto"]
    cdir = outdir / case
    cdir.mkdir(parents=True, exist_ok=True)
    (cdir / "ontology_base.json").write_text(json.dumps(onto, ensure_ascii=False, indent=1), encoding="utf-8")
    return onto


# 30 個案例逐一建構。
def main():
    outdir = RES
    sel = json.loads((TR / "selection.json").read_text(encoding="utf-8"))
    for d in sel["domains"]:
        build_case(d["domain"], outdir)
    (outdir / "macq_patch_note.json").write_text(json.dumps(PATCH_NOTE, ensure_ascii=False, indent=1),
                                                 encoding="utf-8")
    print("built", len(sel["domains"]))


if __name__ == "__main__":
    main()
