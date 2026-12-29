# 【這支程式在做什麼】做法 C：讓 LLM 把 Domain 的詞對到 SUMO 的類別。
#   make_jobs()：每種詞彙出一題，存在 llm/jobs/（在這台電腦做）
#   llm/run_llm.py：在學校主機逐題問 Ollama，回答存在 llm/llm_cache/
#   from_cache()：讀快取，轉成和做法 A 一樣的格式（沒有快取就報錯停止，不重新問）
#
# LLM 只看得到：:types、:predicates、動作名稱和參數（和之前 LLM 版一樣，§2.2 允許的資訊）。
# 看不到前提和效果、看不到草稿、看不到答案，也不知道這個 Domain 有沒有錯。
# 【參考文獻】類別定義抄自 SUMO 的 documentation（Merge.kif），寫在題目裡。
import hashlib
import json

from sumo_paths import LLM_CACHE, LLM_JOBS

MODEL = {"model": "qwen3.5:27b", "temperature": 0, "seed": 42, "num_ctx": 16384, "think": False}

PROMPT = """You map the vocabulary of a PDDL planning domain to concepts of the SUMO upper ontology.
SUMO definitions:
- TransportationDevice / Vehicle: "a Device which serves as the instrument in a Transportation Process which carries the patient of the Process from one point to another", e.g. cars, trucks, ferries, airplanes.
- Region: "a topographic location"; includes GeographicArea, City, Airport, places and positions.
- Translocation: "Motions in which an object moves from one place to another" (Driving, Flying, Walking).
- Putting: "Processes where something is put in a location" (the location is the destination).
- Removing: "Processes where something is taken away from a location" (the location is the origin).
- located: (located ?OBJ ?PLACE) — the object is at a place.
- contains: (contains ?CONTAINER ?OBJ) — the object is inside a container or vehicle.

Domain vocabulary (names only):
{vocab}

Answer with JSON only, in exactly this shape:
{{"actions": {{"<action name>": {{"kind": "Translocation|Putting|Removing|None",
   "params": {{"<parameter name>": "Vehicle|Region|Other|Unknown"}}}}}},
  "predicates": {{"<binary predicate name>": "located|contained|none"}}}}
Rules: "located" means (p ?x ?y) says ?x is at place ?y. "contained" means (p ?x ?y) says ?x is inside vehicle or container ?y.
Give "Unknown" or "None" when the names do not tell you. Use every action, parameter and binary predicate exactly as written."""


def vocab_text(vocab):
    """把 Domain 的名稱寫成文字：types、predicates（含參數型別）、動作（含參數）。不含前提和效果。"""
    lines = [f"types: {' '.join(vocab['types']) or '(none)'}", "predicates:"]
    for p, args in vocab["predicates"].items():
        lines.append("  (" + " ".join([p] + [f"{a} - {t}" if t else a for a, t in args]) + ")")
    lines.append("actions:")
    for a, args in vocab["actions"].items():
        lines.append(f"  {a}(" + " ".join(f"{x} - {t}" if t else x for x, t in args) + ")")
    return "\n".join(lines)


def prompt_of(vocab):
    return PROMPT.format(vocab=vocab_text(vocab))


def key(prompt):
    """快取的檔名：用「模型參數＋題目全文」算指紋，題目或參數一改，就會是新的一題。"""
    return hashlib.sha256((json.dumps(MODEL, sort_keys=True) + prompt).encode("utf-8")).hexdigest()[:20]


def make_job(vocab):
    """把題目存到 llm/jobs/<指紋>.json，給學校主機的 run_llm.py 用。"""
    p = prompt_of(vocab)
    k = key(p)
    LLM_JOBS.mkdir(parents=True, exist_ok=True)
    (LLM_JOBS / f"{k}.json").write_text(json.dumps({"key": k, "prompt": p, "model": MODEL}, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    return k


# 【改過一次，2026-12-17】讀名字的方式（看到 LLM 回答後才改，報告要標明）
#   第一次跑時，LLM 把題目裡的整行抄來當名字，例如
#     動作 "load-truck(?obj ?truck ?loc)"、參數 "?h - hand"、predicate "(at ?obj ?loc)"
#   程式找不到 "load-truck"、"?h"、"at"，全部當成不知道，一行都沒標。
#   現在只取名字本身。LLM 的回答沒有重問、沒有改；答案也還沒看。
def name_of_action(k):
    """「load-truck(?obj ?truck ?loc)」→「load-truck」"""
    return k.split("(")[0].strip().lower()


def name_of_param(k):
    """「?h - hand」→「?h」；沒寫問號的補上問號"""
    k = k.split(" - ")[0].strip().lower()
    return k if k.startswith("?") else "?" + k


def name_of_pred(k):
    """「(at ?obj ?loc)」→「at」"""
    k = k.strip().lstrip("(").split()
    return k[0].lower() if k else ""


def from_cache(vocab):
    """讀 LLM 的回答，換成和做法 A 一樣的格式。沒有快取就停止，不會重新問。
    LLM 回答不合規定的部分（拼錯、漏掉）一律當成「不知道」，不檢查那一部分。"""
    p = prompt_of(vocab)
    f = LLM_CACHE / f"{key(p)}.json"
    if not f.exists():
        raise SystemExit(f"沒有這一題的 LLM 快取：{f.name}。請先在學校主機跑 llm/run_llm.py。")
    rec = json.loads(f.read_text(encoding="utf-8"))
    assert rec["prompt"] == p, "快取裡的題目和現在的不一樣"
    ans = rec["parsed"] or {}
    # LLM 的類別 → 程式裡的類別；Unknown 或其他字都變成 None（不知道）
    conv = {"Vehicle": "VEHICLE", "Region": "PLACE", "Other": "OTHER"}
    kinds = {"Translocation": "MOVE", "Putting": "PUT", "Removing": "REMOVE"}
    la = {name_of_action(k): v for k, v in (ans.get("actions") or {}).items() if isinstance(v, dict)}
    actions = {}
    for a, params in vocab["actions"].items():
        got = la.get(a.lower(), {})
        gp = {name_of_param(k): v for k, v in (got.get("params") or {}).items()}
        actions[a.lower()] = {"kind": kinds.get(got.get("kind")),
                              "params": {x.lower(): {"category": conv.get(gp.get(x.lower()))} for x, _ in params}}
    # 只收兩格的 predicate；located → at 那種，contained → in 那種
    rel = {"located": "located", "contained": "inside"}
    preds = {p.lower(): len(v) for p, v in vocab["predicates"].items()}
    got_rel = {name_of_pred(p): r for p, r in (ans.get("predicates") or {}).items()}
    relations = {p: rel[r] for p, r in got_rel.items() if r in rel and preds.get(p) == 2}
    return {"method": "llm", "actions": actions, "relations": relations}
