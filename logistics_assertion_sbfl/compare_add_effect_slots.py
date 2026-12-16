"""Compare the two H30 runs and check that only candidate membership changed."""

import argparse
import csv
from pathlib import Path
from statistics import mean

from src.utils import read_json, write_json


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def compare(folder):
    baseline, expanded = (folder / name for name in ("baseline", "with_slots"))
    before, after = (read_json(run / "run_manifest.json") for run in (baseline, expanded))
    assert not before.get("include_add_effect_slots", False) and after["include_add_effect_slots"]
    assert before["cases"] == after["cases"] and len(before["cases"]) == 30
    assert before["input_sha256"] == after["input_sha256"]
    assert all(m["all_blind_rankings_saved_before_gold_loaded"] for m in (before, after))
    cases = before["cases"]
    summaries, top_sizes = ([], []), ([], [])
    original_candidates = 0
    for cid in cases:
        old, new = baseline / cid, expanded / cid
        assert (old / "trace_labels.csv").read_bytes() == (new / "trace_labels.csv").read_bytes(), cid
        rankings = [{r["assertion_id"]: r for r in csv_rows(run / "ranking_blind.csv")} for run in (old, new)]
        matrices = [{r["assertion_id"]: r for r in csv_rows(run / "coverage_matrix.csv")} for run in (old, new)]
        r0, r1 = rankings
        assert r0.keys() <= r1.keys(), cid
        added = r1.keys() - r0.keys()
        assert len(added) == 6 and all(r1[i]["component_type"] == "add_effect_slot" for i in added), cid
        assert {r1[i]["action"] for i in added} == {r["action"] for r in r0.values()}, cid
        for aid in r0:
            assert matrices[0][aid] == matrices[1][aid], (cid, aid, "coverage changed")
            fields = ("action", "section", "literal", "component_type", "ef", "ep",
                      "total_failure_traces", "ochiai")
            assert all(r0[aid][key] == r1[aid][key] for key in fields), (cid, aid, "score changed")
        original_candidates += len(r0)
        for index, run in enumerate((old, new)):
            summaries[index].append(read_json(run / "summary.json"))
            top_sizes[index].append(sum(int(r["best_rank"]) == 1 for r in rankings[index].values()))

    shared = {r["case_id"] for r in summaries[0] if r["ground_truth_in_candidate_set"]}
    metrics = []
    for rows, sizes in zip(summaries, top_sizes):
        ranked = [r for r in rows if r["ground_truth_in_candidate_set"]]
        paired = [r for r in ranked if r["case_id"] in shared]
        assert len(paired) == len(shared)
        metrics.append({"cases": len(rows), "rankable": len(ranked),
                        **{f"strict_top{k}": sum(r[f"strict_top{k}"] for r in rows) for k in (1, 3, 5)},
                        "top_group_hits": sum(r["tie_aware_top1"] for r in rows),
                        "mean_top_group_size": mean(sizes),
                        "mean_expected_rank": mean(r["average_rank"] for r in ranked),
                        "paired_cases": len(paired),
                        "paired_mean_expected_rank": mean(r["average_rank"] for r in paired)})
    assert (metrics[0]["strict_top1"], metrics[0]["top_group_hits"], len(shared),
            round(metrics[0]["mean_expected_rank"], 2)) == (0, 27, 27, 10.33)
    omitted = [r for r in summaries[1] if r["case_id"] not in shared]
    assert {r["case_id"] for r in omitted} == {"H21", "H23", "H25"}
    assert all(r["ground_truth_candidate_kind"] == "add_effect_slot" for r in omitted)
    old_ranks = {r["case_id"]: r["average_rank"] for r in summaries[0] if r["case_id"] in shared}
    shifts = [r["average_rank"] - old_ranks[r["case_id"]] for r in summaries[1] if r["case_id"] in shared]
    output = {"baseline": metrics[0], "with_slots": metrics[1],
              "unchanged_existing_candidate_scores_and_coverage": original_candidates,
              "paired_rank_changes": {"worse": sum(d > 0 for d in shifts),
                                      "unchanged": sum(d == 0 for d in shifts),
                                      "better": sum(d < 0 for d in shifts)},
              "deleted_add_effect_cases": [
                  {"case_id": r["case_id"], "slot": r["ground_truth_assertion"], "ochiai": r["ground_truth_score"],
                   "best_rank": r["best_rank"], "worst_rank": r["worst_rank"],
                   "strict_rank": r["worst_rank"], "expected_rank": r["average_rank"],
                   "in_highest_score_group": r["tie_aware_top1"]} for r in omitted]}
    write_json(folder / "comparison.json", output)

    def ratio(m, key):
        return f"{m[key]}/{m['cases']}（{m[key] / m['cases']:.1%}）"

    lines = ["# Logistics H30：加入 add effect 缺漏空位前後比較", "",
             "| 指標 | 原版：現有 assertions | 新版：現有 assertions＋add effect 空位 |",
             "|---|---:|---:|"]
    for label, key in (("候選集涵蓋率", "rankable"), ("Strict Top-1", "strict_top1"),
                       ("Strict Top-3", "strict_top3"), ("Strict Top-5", "strict_top5"),
                       ("最高分群組涵蓋率", "top_group_hits")):
        lines.append(f"| {label} | " + " | ".join(ratio(m, key) for m in metrics) + " |")
    for label, key, denom in (
            ("最高分群組平均大小", "mean_top_group_size", "cases"),
            ("平均期望名次（各組可排名案例）", "mean_expected_rank", "rankable"),
            ("平均期望名次（共同可排名案例）", "paired_mean_expected_rank", "paired_cases")):
        lines.append(f"| {label} | " + " | ".join(f"{m[key]:.2f}（{m[denom]} 案）" for m in metrics) + " |")
    lines.extend(["", "表註：Strict 名次採同分區間的最差名次；期望名次採區間中點。最高分群組大小按全部 30 案平均。"
                  "新版的缺漏命中是動作及 add effect 部位的命中，不指明缺少的 literal。", "",
                  "| 案例 | 評估對應空位 | Ochiai | 同分區間 | Strict 名次 | 期望名次 | 進入最高分群組 |",
                  "|---|---|---:|---|---:|---:|---|"])
    for r in output["deleted_add_effect_cases"]:
        hit = "是" if r["in_highest_score_group"] else "否"
        lines.append(f"| {r['case_id']} | {r['slot']} | {r['ochiai']:.4f} | {r['best_rank']}～{r['worst_rank']} | "
                     f"{r['strict_rank']} | {r['expected_rank']:.2f} | {hit} |")
    (folder / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Folder containing baseline and with_slots")
    print(compare(parser.parse_args().folder))
