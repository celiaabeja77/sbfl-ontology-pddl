# 【這支程式在做什麼】依可疑分數排名次。
# 同分的不硬分先後，共用一個名次區間。例：22 行並列第一，這 22 行的名次都是 1～22。
"""Exact-score ties receive one shared rank interval, never an arbitrary rank."""

import math
from dataclasses import asdict
from itertools import groupby

from .ochiai import ochiai


# 【核心】排名次：分數由高到低，同分的一組共用名次區間。
def tie_aware_ranking(rows):
    rows = [dict(row) for row in rows]
    # 檢查：沒有重複的行，分數都在 0～1 之間
    if len({row["assertion_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate assertion_id in ranking.")
    if any(not math.isfinite(row["ochiai"]) or not 0 <= row["ochiai"] <= 1 for row in rows):
        raise ValueError("Ochiai scores must be finite and between zero and one.")
    # 分數由高到低排
    # Stable order inside a group is display order only; no per-item rank exists.
    rows.sort(key=lambda row: row["ochiai"], reverse=True)
    # start＝目前這一組從第幾名開始
    ranked, start = [], 1
    # 把同分的分成一組，一組一組處理
    for _, group in groupby(rows, key=lambda row: row["ochiai"]):
        tied = list(group)
        # end＝這一組到第幾名結束。例：從第 1 名開始、共 22 行 → 到第 22 名
        end = start + len(tied) - 1
        for row in tied:
            # best_rank＝最好名次（Tie-aware 用這個）
            # worst_rank＝最差名次（Strict 用這個）
            # average_rank＝兩者的中點（期望名次）
            # tie_group_size＝這一組有幾行同分
            row.update(best_rank=start, worst_rank=end, average_rank=(start + end) / 2,
                       tie_group_size=len(tied))
            ranked.append(row)
        # 下一組從下一個名次開始
        start = end + 1
    return ranked


# 替一個案例的每一行算分數，再交給上面的函式排名次。
def rank_assertions(case_id, assertions, counts):
    rows = []
    for assertion in assertions:
        # 這一行的基本資料：編號、屬於哪個動作、是前提還是效果、內容
        fields = asdict(assertion)
        fields.pop("index")
        # 這一行的 ef、ep、F
        spectrum = counts[assertion.assertion_id]
        rows.append({"case_id": case_id, **fields, **spectrum,
                     # 算 Ochiai 分數
                     "ochiai": ochiai(spectrum["ef"], spectrum["ep"],
                                      spectrum["total_failure_traces"])})
    return tie_aware_ranking(rows)
