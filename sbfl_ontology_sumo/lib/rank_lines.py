# 【這支程式在做什麼】排名函式 rank()。
# 從 sbfl_ontology_locm/rank_lines.py 原封不動複製過來（只複製這一個函式），
# 這樣不用把整個 sbfl_ontology_locm 一起帶走。v5 也是用這個函式排名的。
import math


# 排名：分數大的在前面，同分的共用一個名次區間。
#   rows    ：錯誤 Domain 的每一行
#   use_sbfl：要不要用 SBFL
#   score   ：每一行的分數，寫成（是否可疑, 規則 1～5 的分數）
# 回傳 [(行, 最好名次, 最差名次), ...]
def rank(rows, use_sbfl, score):
    # SBFL 的最高分
    top = max(r["ochiai"] for r in rows)
    # group：要重排的行。用 SBFL：只重排並列第一的那一群；不用 SBFL：全部一起排
    # （分數是小數，用 isclose 比較，避免小數誤差）
    group = [r for r in rows if not use_sbfl or math.isclose(r["ochiai"], top)]
    # rest：不重排的行。不用 SBFL 時是空的
    rest = [r for r in rows if use_sbfl and not math.isclose(r["ochiai"], top)]
    # 分數大的排前面。分數有兩個數字，先比第一個，一樣再比第二個。
    # 例：(1, 0) 排在 (0, 2) 前面，因為 1 > 0，代表可疑的行優先
    group.sort(key=lambda r: score[r["assertion_id"]], reverse=True)

    # 給名次。同分的行共用一個名次區間，例如：
    #   行   分數     名次
    #   A   (1, 0)   1～1
    #   B   (0, 2)   2～3
    #   C   (0, 2)   2～3   ← B、C 同分
    #   D   (0, 0)   4～4
    # i 是同分群的開頭，j 往後找到同分群的結尾
    out, i = [], 0
    while i < len(group):
        j = i
        while j < len(group) and score[group[j]["assertion_id"]] == score[group[i]["assertion_id"]]:
            j += 1
        # 程式從 0 開始數，名次從 1 開始，所以最好名次是 i + 1；最差名次是 j
        out += [(r, i + 1, j) for r in group[i:j]]
        # 跳到下一群
        i = j
    # 群組外的維持 SBFL 原本的名次
    return out + [(r, int(r["best_rank"]), int(r["worst_rank"])) for r in rest]
