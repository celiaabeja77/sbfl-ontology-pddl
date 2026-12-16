# 【這支程式在做什麼】SBFL 的總開關：算出錯誤 Domain 每一行的可疑分數和名次。
#   1. 把錯誤 Domain 拆成一行一行的前提和效果      → src/pddl_assertions.py
#   2. 看每一行被哪些測試用到，數出 ef、ep          → src/assertion_coverage.py
#   3. 用 Ochiai 公式算可疑分數                     → src/ochiai.py
#   4. 依分數排名次，同分的共用一個名次區間         → src/ranking.py
#   5. 所有案例的名次都存好之後，才讀正確答案算成績 → src/evaluation.py、baseline_topk.py
# 名詞：
#   assertion（候選）  Domain 裡的一行前提或效果
#   trace（測試紀錄）  一個測試的執行過程，每案 4 條：2 條成功、2 條失敗
# 注意：這是加了註解的副本，只給閱讀用。要執行請用 logistics_assertion_sbfl/ 裡的原檔。
"""Pure assertion-touch SBFL + Ochiai on the existing Logistics H30 traces.

The nine copied baseline modules are unchanged. This adapter handles the new
directory layout and explicit `success` labels. All blind rankings are written
before evaluation metadata is loaded. No planning or simulation is performed.
"""

import argparse
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

from baseline_topk import aggregate_metrics, topk_for_case
from src.assertion_coverage import action_parameters, count_spectrum, parse_coverage_trace
from src.evaluation import evaluate_ground_truth, same_action_tie_check
from src.pddl_assertions import Assertion, DomainAssertions, load_domain, tokenize
from src.ranking import rank_assertions
from src.utils import DataError, read_json, write_csv, write_json


# 「用到」的規則名稱：前提有被檢查就算用到，效果有被執行就算用到
POLICY = "precondition_checked_effect_applied"
# 測試紀錄放在哪裡
TRACE_ROOT = Path("traces/official_2success_2failure/by_domain")
# 要看 Top-1、Top-3、Top-5
KS = (1, 3, 5)
# 「空位」的類型名稱（說明見 add_effect_slot）
ADD_EFFECT_SLOT_COMPONENT = "add_effect_slot"
# 名次檔 ranking_blind.csv 的欄位
RANK_FIELDS = ("case_id", "assertion_id", "action", "section", "component_type", "literal",
               "ef", "ep", "total_failure_traces", "ochiai", "best_rank", "worst_rank",
               "average_rank", "tie_group_size")
# 每案成績 summary.csv 的欄位
SUMMARY_FIELDS = ("case_id", "status", "coverage_policy", "evaluation_status", "group_id", "group_title",
                  "operation", "num_assertions", "num_traces", "num_success_traces", "num_failure_traces",
                  "ground_truth_in_candidate_set", "ground_truth_assertion", "reference_fault_slot",
                  "original_assertion", "replacement_assertion", "ef", "ep", "total_failure_traces",
                  "ground_truth_score", "best_rank", "worst_rank", "average_rank", "tie_group_size",
                  "strict_top1", "strict_top3", "strict_top5", "tie_aware_top1", "tie_aware_top3", "tie_aware_top5",
                  "same_action_coverage_identical", "same_action_ef_ep_identical", "same_action_score_identical", "notes")
# 每案 Top-K 結果的欄位
TOPK_FIELDS = ("case_id", "k", "num_candidates", "evaluation_status", "ground_truth_assertion",
               "strict_hit", "tie_aware_hit")
# 總命中率的欄位
METRIC_FIELDS = ("scope", "k", "num_evaluated_cases", "num_rankable_cases", "num_missing_assertion_cases",
                 "strict_hits", "strict_accuracy", "tie_aware_hits", "tie_aware_accuracy")


# 算一個檔案的指紋（SHA-256），用來確認檔案沒被改過。
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# 算整個資料夾裡每個檔案的指紋。
def fingerprint(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


# 存成 CSV，沒有值的欄位留空。
def csv_output(path, fields, rows):
    write_csv(path, fields, ({field: row.get(field, "") for field in fields} for row in rows))


# 檢查測試紀錄的成功／失敗標記，並換成後面程式要的欄位名稱（test_passed）。
# 只看檔案裡寫的 success，不從檔名或正確答案猜。
def adapt_trace(raw):
    """Map an explicit label, never an S/F filename or ground truth."""
    # 這三個欄位都必須是 true 或 false
    for name in ("success", "sequence_completed", "full_goal_reached"):
        if type(raw.get(name)) is not bool:
            raise DataError(name + " must be an explicit JSON boolean")
    # 成功＝計畫全部做完，而且達成目標；對不上就報錯
    if raw["success"] != (raw["sequence_completed"] and raw["full_goal_reached"]):
        raise DataError("success contradicts completion AND full original goal")
    # 成功／失敗還要和驗證器的結果一致
    if raw.get("validator_status") not in {"VALID", "INVALID"}:
        raise DataError("Missing supported validator status")
    if raw["success"] != (raw["validator_status"] == "VALID"):
        raise DataError("Simulator label and validator disagree")
    # In-memory schema translation only: original JSON bytes are never edited.
    return {**raw, "test_passed": raw["success"]}


# 做一個「空位」，代表這個動作可能漏寫了一條新增效果。
# 漏寫的那一行不在 Domain 裡，沒辦法被排名，所以用空位代替它。
def add_effect_slot(action):
    return Assertion(f"{action}.add_effect_slot", action, "effect", 0,
                     ADD_EFFECT_SLOT_COMPONENT, "⊥")


# 【核心】算一個案例的 SBFL 名次。只用錯誤 Domain 和它的 4 條測試紀錄，不看正確答案。
def score_case(project, case_id, *, include_add_effect_slots=False):
    """Read only the mutant Domain and its four mutant traces."""
    # 讀錯誤 Domain，拆成一行一行的前提和效果
    domain_path = project / case_id / "domain.pddl"
    domain = load_domain(domain_path)
    # 每個動作加一個空位（沒開這個選項就不加）
    slots = tuple(add_effect_slot(name) for name in domain.action_names) if include_add_effect_slots else ()
    # 候選清單＝Domain 現有的每一行＋空位
    # The existing parser covers non-precondition candidates only on executed
    # steps; it never grounds their literals, so the placeholder stays opaque.
    candidates = DomainAssertions(domain.action_names, domain.assertions + slots)
    # 讀出每個動作有哪些參數
    parameters = action_parameters(domain_path.read_text(encoding="utf-8-sig"))
    # 找出這一案的測試紀錄，一定要剛好 4 條
    files = sorted((project / TRACE_ROOT / case_id).glob("*.trace.json"))
    if len(files) != 4:
        raise DataError(case_id + ": expected exactly four selected traces")
    # 逐條讀測試紀錄，找出它用到哪些行
    traces = []
    for path in files:
        raw = read_json(path)
        # 確認這條紀錄真的是用這個錯誤 Domain 跑出來的
        if raw.get("domain_sha256") != sha(domain_path):
            raise DataError(case_id + ": trace/domain hash mismatch")
        traces.append(parse_coverage_trace(adapt_trace(raw), case_id, candidates, parameters,
                                         path.relative_to(project).as_posix()))
    # 檢查：紀錄沒有重複，而且剛好 2 條成功、2 條失敗
    if len({t.trace_id for t in traces}) != len(traces):
        raise DataError(case_id + ": duplicate trace IDs")
    if sum(t.passed for t in traces) != 2:
        raise DataError(case_id + ": expected two successes and two failures")
    # 覆蓋表：每一行在 4 條紀錄裡有沒有被用到（1＝有，0＝沒有）
    coverage = {a.assertion_id: tuple(int(a.assertion_id in t.covered_assertions) for t in traces)
                for a in candidates.assertions}
    # 數出每一行的 ef、ep
    counts = count_spectrum(coverage, traces)
    # 算 Ochiai 分數、排名次
    ranking = rank_assertions(case_id, candidates.assertions, counts)
    return {"domain": domain, "candidates": candidates.assertions, "slots": slots,
            "traces": tuple(traces), "coverage": coverage, "ranking": ranking}


# 對答案：看正確答案排第幾名。所有案例的名次都存檔之後才會執行。
def evaluate_case(case_id, scored, metadata):
    """Attach gold after scoring; a deleted add effect may match its schema slot."""
    if metadata.get("case_id") != case_id:
        raise DataError("Ground truth case mismatch")
    # original＝原本正確的那一行；replacement＝改錯之後的那一行
    original, replacement = metadata["original_assertion"], metadata["replacement_assertion"]
    # 錯誤類型：delete 刪除（少一行）／add 新增（多一行）／replace 替換（改一行）
    operation = "delete" if replacement is None else "add" if original is None else "replace"
    # 答案資料互相矛盾就報錯
    if original is None and replacement is None:
        raise DataError("Both original and replacement assertions are absent")
    if metadata.get("operation", operation) != operation:
        raise DataError("Inconsistent edit operation")
    # 錯誤的位置，例如 LOAD-TRUCK.effect[2]
    slot = f"{metadata['faulty_action']}.{metadata['component'].lstrip(':')}[{metadata['original_slot_1based']}]"
    # 這一案的基本資料
    summary = {"case_id": case_id, "status": "OK", "coverage_policy": POLICY,
               "group_id": metadata.get("group_id", ""), "group_title": metadata.get("group_title", ""),
               "operation": operation, "num_assertions": len(scored["domain"].assertions),
               "num_traces": len(scored["traces"]), "num_success_traces": sum(t.passed for t in scored["traces"]),
               "num_failure_traces": sum(not t.passed for t in scored["traces"]),
               "reference_fault_slot": slot, "original_assertion": original or "",
               "replacement_assertion": replacement or ""}
    # 刪除類：如果漏掉的是「新增效果」，正解就對應到那個動作的空位
    target = None
    if (operation == "delete" and metadata["component"] == ":effect"
            and tokenize(original)[1].casefold() != "not"):
        target = next((item for item in scored.get("slots", ())
                       if item.action.casefold() == metadata["faulty_action"].casefold()), None)
    if operation == "delete" and target is None:
        # 正解不在候選清單裡：沒有名次，Top-1/3/5 全部算沒命中
        ranking = [{**row, "is_ground_truth": False} for row in scored["ranking"]]
        summary.update(evaluation_status="missing_assertion_not_in_candidate_set",
                       ground_truth_in_candidate_set=False, ground_truth_assertion="",
                       total_failure_traces=summary["num_failure_traces"],
                       notes="Deleted gold literal is absent from existing-assertion candidates; no score or rank is fabricated. Counted as a miss in all-case exact-assertion accuracy.")
        for k in KS:
            summary[f"strict_top{k}"] = summary[f"tie_aware_top{k}"] = False
    else:
        # 正解在候選清單裡：看它排第幾名
        adapted_gold = ({"assertion_id": target.assertion_id} if target else
                        {"assertion_id": slot, "faulty_action": metadata["faulty_action"],
                         "component_section": metadata["component"],
                         "assertion_index_1based": metadata["original_slot_1based"],
                         "injected_assertion": replacement})
        _, evaluation, ranking = evaluate_ground_truth(
            adapted_gold, scored.get("candidates", scored["domain"].assertions), scored["ranking"])
        # gold＝正解的排名資料
        gold = next(r for r in ranking if r["is_ground_truth"])
        summary.update(evaluation, evaluation_status="rankable", ground_truth_in_candidate_set=True,
                       ef=gold["ef"], ep=gold["ep"], total_failure_traces=gold["total_failure_traces"],
                       notes=("Deleted add effect mapped to its pre-ranked schema slot; missing literal not identified."
                              if target else "Binary assertion-touch SBFL + Ochiai; exact-score ties retained. Gold is evaluation only."))
    # 有用空位時，多記幾個欄位
    if scored.get("slots"):
        summary.update(num_candidates=len(ranking), num_add_effect_slots=len(scored["slots"]),
                       ground_truth_candidate_kind=("add_effect_slot" if target else
                                                    "assertion" if operation != "delete" else "absent"))
    # 檢查：出錯的動作裡，是不是每一行都同分
    tie_rows, tie_checks = same_action_tie_check(metadata["faulty_action"], ranking, scored["coverage"])
    summary.update(tie_checks)
    return {**scored, "ranking": ranking, "summary": summary, "tie_checks": tie_checks,
            "tie_rows": tie_rows}


# 計算 Top-1/3/5 命中率，分兩種：全部案例、只算排得出名次的案例。
def compute_metrics(topk_summary, *, include_add_effect_slots=False):
    metrics = []
    for scope, selected in (("all_cases_missing_assertions_count_as_misses", topk_summary),
                            ("rankable_candidate_cases" if include_add_effect_slots else "rankable_existing_assertion_cases",
                             [r for r in topk_summary if r["evaluation_status"] == "rankable"])):
        for row in aggregate_metrics(selected):
            at_k = [r for r in selected if r["k"] == row["k"]]
            metrics.append({"scope": scope, **row,
                            "num_rankable_cases": sum(r["evaluation_status"] == "rankable" for r in at_k),
                            "num_missing_assertion_cases": sum(r["evaluation_status"] != "rankable" for r in at_k)})
    return metrics


# 存檔（blind＝還沒看過正確答案）。
# sbfl_ontology_llm 讀的就是這裡存的 ranking_blind.csv。
def write_blind(output, case_id, scored):
    folder = output / case_id
    # 每一行的分數和名次
    csv_output(folder / "ranking_blind.csv", RANK_FIELDS, scored["ranking"])
    ids = [t.trace_id for t in scored["traces"]]
    # 覆蓋表：每一行被哪幾條紀錄用到
    csv_output(folder / "coverage_matrix.csv", ("assertion_id", *ids),
               ({"assertion_id": a, **dict(zip(ids, v))} for a, v in scored["coverage"].items()))
    # 每條紀錄是成功還是失敗
    csv_output(folder / "trace_labels.csv", ("trace_id", "result", "problem_origin", "label_field", "source_file"),
               ({"trace_id": t.trace_id, "result": "success" if t.passed else "failure",
                 "problem_origin": t.problem_origin, "label_field": "success", "source_file": t.source_file}
                for t in scored["traces"]))


# 產生給人看的報告 report.md、top_k.md。只是排版，不影響名次。
def write_reports(output, summaries, topk_summary, metrics, *, include_add_effect_slots=False):
    all_metrics = [m for m in metrics if m["scope"].startswith("all_cases")]
    supported = [m for m in metrics if m["scope"].startswith("rankable_")]
    # 正解不在候選清單裡的案例
    missing = [s["case_id"] for s in summaries if not s["ground_truth_in_candidate_set"]]
    # 報告開頭：方法說明
    lines = ["# Logistics SBFL＋Ochiai", "",
             f"{len(summaries)} 個錯誤版本；{sum(s['num_traces'] for s in summaries)} 條既有軌跡；"
             f"{sum(s['num_success_traces'] for s in summaries)} 成功／{sum(s['num_failure_traces'] for s in summaries)} 失敗。每版獨立計分。", "",
             "Coverage 沿用 Depot baseline：precondition 的 grounded literal 出現在檢查紀錄就算碰到，無論真值；"
             "動作 executed=true 時，其所有無條件 STRIPS effects 都算碰到，包含未改變狀態的效果。每條軌跡每條 assertion 只記 0/1。", "",
             "Ochiai = ef / sqrt(F × (ef + ep))；ef、ep 分別是碰到它的失敗、成功軌跡數；F 是該版全部失敗軌跡數，本資料每版 F=2。分母為零時分數為 0。", "",
             ("每個 Action Schema 加入一個 add effect 空位（⊥）；動作實際執行才算覆蓋。"
              if include_add_effect_slots else "候選集僅含現有 assertions。"), "",
             "先完成所有候選的盲排名，才載入 evaluation/fault_info。正確 Domain、reference traces、狀態差異、條件真值與首次偏離均不參與計分。", "",
             "Strict Top-K：worst_rank ≤ K；Tie-aware Top-K：best_rank ≤ K。候選清單保留完整同分群組，所以可超過 K 條。", "",
             "## Top-1／3／5（全部案例）", "",
             ("刪除 add effect 的案例在評估時對應到該動作的空位；這只評估缺漏位置，不評估被刪除的 literal。"
              if include_add_effect_slots else
              "缺失 assertion 在此 baseline 沒有候選槽位；全案例 exact-assertion 指標將這類案例計為未命中。"), "",
             "| K | 案例數 | Strict Accuracy | Tie-aware Accuracy |", "|---:|---:|---:|---:|"]
    # 表：全部案例的 Top-1/3/5
    for m in all_metrics:
        lines.append(f"| {m['k']} | {m['num_evaluated_cases']} | {m['strict_accuracy']:.2%} ({m['strict_hits']}/{m['num_evaluated_cases']}) | {m['tie_aware_accuracy']:.2%} ({m['tie_aware_hits']}/{m['num_evaluated_cases']}) |")
    # 表：只算排得出名次的案例
    lines.extend(["", "## 真正錯誤仍存在於候選集的案例", "",
                  "這是候選集涵蓋範圍內的補充指標，不能取代全案例結果。", "",
                  "| K | 可排名案例數 | Strict Accuracy | Tie-aware Accuracy |", "|---:|---:|---:|---:|"])
    for m in supported:
        fmt = lambda value: f"{value:.2%}" if isinstance(value, (int, float)) else "N/A"
        lines.append(f"| {m['k']} | {m['num_evaluated_cases']} | {fmt(m['strict_accuracy'])} ({m['strict_hits']}/{m['num_evaluated_cases']}) | {fmt(m['tie_aware_accuracy'])} ({m['tie_aware_hits']}/{m['num_evaluated_cases']}) |")
    # 表：每案正解的分數和名次
    lines.extend(["", "## SBFL 排名結果", "",
                  "無對應候選的缺失案例只顯示原版故障位置，ef、ep、score、rank 留空；被刪除的 literal 不參與計分。", "",
                  "| Case | 編輯 | 真正錯誤／原版缺失位置 | ef | ep | F | Ochiai | 排名區間 | 並列數 |",
                  "|---|---|---|---:|---:|---:|---:|---|---:|"])
    for s in summaries:
        present = s["ground_truth_in_candidate_set"]
        location = s.get("ground_truth_assertion") or s["reference_fault_slot"] + "（已刪除）"
        score = f"{s['ground_truth_score']:.6f}" if present else "—"
        rank = f"{s['best_rank']}～{s['worst_rank']}" if present else "無對應候選"
        lines.append(f"| {s['case_id']} | {s['operation']} | {location} | {s.get('ef', '—')} | {s.get('ep', '—')} | {s['num_failure_traces']} | {score} | {rank} | {s.get('tie_group_size', '—')} |")
    # 表：每案 Top-1/3/5 各有幾個候選、有沒有命中
    lines.extend(["", "## Top-K 候選數與命中", "",
                  "| Case | Top-1 候選數 | Top-3 候選數 | Top-5 候選數 | Strict 最小命中 K（1/3/5） | Tie-aware 最小命中 K（1/3/5） |",
                  "|---|---:|---:|---:|---|---|"])
    for s in summaries:
        rows = [r for r in topk_summary if r["case_id"] == s["case_id"]]
        first = lambda key: next((f"Top-{r['k']}" for r in rows if r[key]), "未命中")
        lines.append(f"| {s['case_id']} | {rows[0]['num_candidates']} | {rows[1]['num_candidates']} | {rows[2]['num_candidates']} | {first('strict_hit')} | {first('tie_aware_hit')} |")
    # 觀察：正解在不在並列第一、並列第一有幾行
    rankable = [s for s in summaries if s["ground_truth_in_candidate_set"]]
    if rankable:
        top_gold = sum(s["best_rank"] == 1 for s in rankable)
        sizes = [s["tie_group_size"] for s in rankable if s["best_rank"] == 1]
        lines.extend(["", "## 本次觀察", "",
                      f"- {len(rankable)} 個可排名案例中，{top_gold} 案真正錯誤位於最高分群組；這是候選群組命中，不能解讀為唯一第一名。"])
        if sizes:
            lines.append(f"- 真正錯誤所在的最高分群組有 {min(sizes)}～{max(sizes)} 條並列。")
        for s in rankable:
            candidate_count = s.get("num_candidates", s["num_assertions"])
            if s["tie_group_size"] == candidate_count:
                lines.append(f"- {s['case_id']} 的全部 {candidate_count} 個候選都同分，這一案的分數未縮小候選範圍。")
    # 這份結果的解讀範圍
    lines.extend(["", "## 解讀範圍", "",
                  f"- 缺失 assertion 案例：{'、'.join(missing) if missing else '無'}。它們仍有其餘現有 assertions 的完整排名。",
                  "- 本次使用套件內已選定的每版 2 成功＋2 失敗，並非全部 50 題都投入 SBFL，各版本使用的四個 Problem 也可能不同。",
                  "- 成功／失敗平衡與案例保留條件屬資料選樣設計；結果是這個選定子集的定位表現。",
                  "- 同分代表此 coverage 與分數不能排序群組內候選；顯示順序不是額外的名次。",
                  "- 每案 ranking_blind.csv、ranking.csv、coverage_matrix.csv、trace_labels.csv、top1/3/5.csv 可供追查。",
                  "- 本次沒有新建 fault、改寫 Problem／Goal／Plan／Trace、重新規劃、重新模擬、使用模型或進行 repair。", ""])
    # 存檔
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")
    (output / "top_k.md").write_text("\n".join(lines[:lines.index("## SBFL 排名結果")]) + "\n\n逐案候選數與完整排名見 report.md。\n", encoding="utf-8")


# 主流程：全部算完名次 → 對答案 → 統計、存檔。
def run(project, output, cases=None, emit=print, *, include_add_effect_slots=False):
    project, output = Path(project).resolve(), Path(output).resolve()
    # 輸出不能放在輸入資料夾裡，避免蓋掉原始資料
    if output == project or project in output.parents or output in project.parents:
        raise DataError("Output must be separate from, and not an ancestor of, the input package")
    # 找出所有案例（名稱是 H 加數字的資料夾）
    discovered = sorted(p.name for p in project.iterdir() if p.is_dir() and re.fullmatch(r"H\d+", p.name))
    if cases is None:
        cases = discovered
    if not cases or any(c not in discovered for c in cases):
        raise DataError("No cases or an unknown case selected")
    # 有空位和沒空位的結果不能存在同一個資料夾
    if (output / "run_manifest.json").exists():
        previous = read_json(output / "run_manifest.json")
        if previous.get("include_add_effect_slots", False) != include_add_effect_slots:
            raise DataError("Use a separate output directory for each candidate policy.")
    # 先記下輸入檔的指紋，之後用來確認沒被改過
    scoring_paths = [path for cid in cases for path in
                     [project / cid / "domain.pddl", *(project / TRACE_ROOT / cid).glob("*.trace.json")]]
    scoring_before = {p.relative_to(project).as_posix(): sha(p) for p in scoring_paths}
    scored_cases, blind_hashes = {}, {}
    # ── 第 1 階段：所有案例算完名次並存檔，這時還沒讀正確答案 ──
    # Barrier: every blind ranking is complete before reading any gold metadata.
    for cid in cases:
        scored = score_case(project, cid, include_add_effect_slots=include_add_effect_slots)
        write_blind(output, cid, scored)
        scored_cases[cid] = scored
        blind_hashes[cid] = sha(output / cid / "ranking_blind.csv")
        emit(f"SCORED {cid}: 4 traces; {len(scored['domain'].assertions)} existing assertions"
             + (f"; {len(scored['slots'])} add-effect slots" if include_add_effect_slots else ""))
    # ── 檢查：所有資料檔都沒被改過 ──
    # The package fingerprint includes the fault records, so even its first
    # byte reads of those records must be after this barrier.
    before = fingerprint(project)
    index = read_json(project / "SHA256SUMS.json")
    for relative, expected in index.items():
        if before.get(relative) != expected:
            raise DataError("Source package hash mismatch: " + relative)
    if any(before.get(relative) != digest for relative, digest in scoring_before.items()):
        raise DataError("A scoring input changed during blind ranking")
    # ── 第 2 階段：讀正確答案，逐案算成績 ──
    summaries, topk_summary = [], []
    for cid, scored in scored_cases.items():
        # 讀這一案的正確答案
        metadata = read_json(project / "evaluation" / cid / "fault_info.json")
        if metadata.get("domain_sha256") != before[f"{cid}/domain.pddl"]:
            raise DataError("Gold/domain hash mismatch: " + cid)
        computed = evaluate_case(cid, scored, metadata)
        summary = computed["summary"]
        summaries.append(summary)
        folder = output / cid
        csv_output(folder / "ranking.csv", (*RANK_FIELDS, "is_ground_truth"), computed["ranking"])
        write_json(folder / "summary.json", summary)
        write_json(folder / "same_action_tie_check.json", computed["tie_checks"])
        # 整理 Top-1/3/5 名單
        candidates, rows = topk_for_case(cid, computed["ranking"])
        for row in rows:
            row["evaluation_status"] = summary["evaluation_status"]
            if not summary["ground_truth_in_candidate_set"]:
                row["strict_hit"] = row["tie_aware_hit"] = False
        for k, selected in candidates.items():
            csv_output(folder / f"top{k}.csv", (*RANK_FIELDS, "is_ground_truth"), selected)
        topk_summary.extend(rows)
        # 確認對答案之後，名次沒有被改過
        if sha(folder / "ranking_blind.csv") != blind_hashes[cid]:
            raise DataError("Blind ranking changed during evaluation")
    # ── 第 3 階段：統計全部案例、存檔 ──
    metrics = compute_metrics(topk_summary, include_add_effect_slots=include_add_effect_slots)
    fields = SUMMARY_FIELDS
    if include_add_effect_slots:
        fields += ("num_candidates", "num_add_effect_slots", "ground_truth_candidate_kind")
    csv_output(output / "summary.csv", fields, summaries)
    csv_output(output / "top_k_summary.csv", TOPK_FIELDS, topk_summary)
    csv_output(output / "top_k_metrics.csv", METRIC_FIELDS, metrics)
    write_reports(output, summaries, topk_summary, metrics, include_add_effect_slots=include_add_effect_slots)
    # 再確認一次輸入檔沒被改過
    after = fingerprint(project)
    if before != after:
        raise DataError("Source input bytes changed")
    # 確認沿用的程式和登記的指紋一樣，有改過就報錯。
    # （所以不能直接在原檔加註解，要另外做這份副本。）
    reuse = read_json(Path(__file__).parent / "baseline_reuse.json")
    for entry in reuse:
        if sha(Path(__file__).parent / entry["copy"]) != entry["sha256"]:
            raise DataError("Reused baseline module changed: " + entry["copy"])
    # 記錄這次用的方法設定
    write_json(output / "method.json", {
        "method": "pure assertion-level SBFL", "formula": "Ochiai",
        "formula_expression": "ef / sqrt(F * (ef + ep)); zero denominator -> 0",
        "coverage_policy": POLICY, "binary_per_trace": True, "condition_truth_used_for_scoring": False,
        "state_difference_used_for_scoring": False, "ground_truth_used_for_scoring": False,
        "reference_model_or_traces_used_for_scoring": False, "ml_or_llm_used": False,
        "explicit_label": "success", "label_consistency": "sequence_completed AND full_goal_reached",
        "preconditions": "Grounded literal in attempted step grounded_preconditions check record",
        "effects": "All unconditional effects of executed actions, including no-op effects",
        "ties": "Exact equal score -> shared best/worst/average rank; no arbitrary tie breaking",
        "include_add_effect_slots": include_add_effect_slots,
        "add_effect_slot_coverage": "One per action schema; binary executed=true" if include_add_effect_slots else None,
        "missing_assertions": ("Deleted add effects map to the pre-ranked schema slot at evaluation; other omissions are misses"
                               if include_add_effect_slots else
                               "No gold-derived virtual candidates; unrankable, counted as misses in all-case accuracy"),
        "strict_topk": "worst_rank <= K", "tie_aware_topk": "best_rank <= K",
        "selected_traces": "Only the four existing mutant traces per case; no reference traces in spectra",
    })
    # 記錄這次執行的資訊：跑了哪些案例、每個檔案的指紋
    write_json(output / "run_manifest.json", {
        "created_at_utc": datetime.now(timezone.utc).isoformat(), "input_project": str(project),
        "cases": list(cases), "case_count": len(cases), "mutant_trace_count": sum(s["num_traces"] for s in summaries),
        "rankable_case_count": sum(s["ground_truth_in_candidate_set"] for s in summaries),
        "missing_assertion_cases": [s["case_id"] for s in summaries if not s["ground_truth_in_candidate_set"]],
        "input_files_before_and_after_identical": True, "source_input_file_count": len(before),
        "source_sha256_index_entries_verified": len(index), "input_sha256": before,
        "all_blind_rankings_saved_before_gold_loaded": True, "blind_ranking_sha256": blind_hashes,
        "include_add_effect_slots": include_add_effect_slots, "scoring_input_sha256": scoring_before,
        "baseline_modules_reused_byte_identically": reuse, "new_planner_runs": 0,
        "new_simulator_runs": 0, "new_faults_created": 0,
    })
    return summaries, metrics


# 讀取命令列選項，然後執行。
def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    # --project：輸入資料的位置
    parser.add_argument("--project", type=Path, default=root.parent / "experiments/logistics_challenge_30_validated")
    # --output：結果要存到哪裡
    parser.add_argument("--output", type=Path, help="Default: results, or results_with_add_effect_slots with slots enabled")
    # --include-add-effect-slots：加上空位（sbfl_ontology_llm 用的是有加空位的結果）
    parser.add_argument("--include-add-effect-slots", action="store_true",
                        help="Rank one generic add-effect omission slot per action schema")
    # --case：只跑一案，不給就全部跑
    parser.add_argument("--case", help="Optional one H case; default all 30 existing cases")
    args = parser.parse_args()
    output = args.output or root / ("results_with_add_effect_slots" if args.include_add_effect_slots else "results")
    summaries, metrics = run(args.project, output, [args.case] if args.case else None,
                             include_add_effect_slots=args.include_add_effect_slots)
    print(f"DONE: {len(summaries)} cases; summary/report in {output.resolve()}")
    # 在畫面上印出 Top-1/3/5
    for row in metrics:
        if row["scope"].startswith("all_cases"):
            print(f"Top-{row['k']}: Strict {row['strict_hits']}/{row['num_evaluated_cases']}; Tie-aware {row['tie_aware_hits']}/{row['num_evaluated_cases']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
