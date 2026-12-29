# 【這支程式在做什麼】每一案：讀 v5 的分數 → 加上 SUMO 的檢查 → 重新排名。不讀正確答案。
#   用法：python rank_sumo.py          做法 A、A2（官方對照表＋小表），順便出 LLM 的題目
#         python rank_sumo.py --llm    再加上做法 C（要先有 LLM 快取，沒有就停止）
# 排名規則（跑之前就定好）：
#   分數＝(第一順位, 第二順位, 規則 1～5)，只重排 SBFL 並列第一的那一群，和 v5 一樣。
#   SUMO 的「種類」放進第一順位（和種類放錯同一級），「移動／放到／拿走」放進第二順位。
# 全部排完存指紋 frozen.json（加 --llm 時存 frozen_llm.json），對答案時會檢查排名沒被改過。
#
# 每一題的輸出（results/<domain>/<案例>/）：
#   mapping_<方法>.json  詞對到 SUMO 的結果（給人檢查）
#   flags_<方法>.json    SUMO 標了哪幾行、理由
#   ranking_<方法>.csv   新的排名
# 方法：sumo_official（A）、sumo_official_typed（A2）、sumo_llm（C，要加 --llm）
import csv
import hashlib
import json
import sys

import sumo_paths as P
import llm_map
import mapping_official
import sumo_check
from pddl_io import read_domain_vocab
from rank_lines import rank   # 原本的排名函式（只讀）


def save(path, data):
    """存 JSON（中文不轉碼，方便人看）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    use_llm = "--llm" in sys.argv
    frozen, jobs = {}, {}
    for group, dom, case, domain, draft_f, base_f in P.all_cases():
        out = P.OUT / dom / case
        # 只讀名稱（types、predicates、動作和參數），給對詞用
        vocab = read_domain_vocab(domain)
        draft = json.loads(draft_f.read_text(encoding="utf-8"))
        rows = list(csv.DictReader(open(base_f, encoding="utf-8")))
        for r in rows:
            r["ochiai"] = float(r["ochiai"])
        # v5 的分數：(第一順位：位置錯誤, 第二順位：其他可疑, 規則 1～5)
        base = {r["assertion_id"]: (int(r["位置錯誤"]), int(r["其他可疑"]), int(r["規則1～5分數"])) for r in rows}
        # 確認：用原本的函式和 v5 的分數，排出來和 v5 存的一模一樣
        for r, b, w in rank(rows, True, base):
            assert (b, w) == (int(r["best_rank"]), int(r["worst_rank"])), (case, r["assertion_id"])
        # 出 LLM 的題目（同一個 domain 的題目都一樣，所以每個 domain 只有一題）
        jobs[dom] = llm_map.make_job(vocab)
        maps = {"sumo_official": mapping_official.build(vocab, draft),
                "sumo_official_typed": mapping_official.build(vocab, draft, typed_only=True)}
        if use_llm:
            maps["sumo_llm"] = llm_map.from_cache(vocab)
        for m, mapping in maps.items():
            # SUMO 標的行：種類 → 第一順位設成 1；動作 → 第二順位設成 1；規則 1～5 不變
            found = sumo_check.violations(rows, mapping, vocab, draft)
            score = {k: (max(v[0], int(found.get(k, ("",))[0] == "種類")),
                         max(v[1], int(found.get(k, ("",))[0] == "動作")), v[2]) for k, v in base.items()}
            save(out / f"mapping_{m}.json", mapping)
            save(out / f"flags_{m}.json", [{"assertion_id": k, "literal": next(r["literal"] for r in rows if r["assertion_id"] == k),
                                            "check": c, "why": w} for k, (c, w) in found.items()])
            f = out / f"ranking_{m}.csv"
            with open(f, "w", encoding="utf-8", newline="") as h:
                wr = csv.writer(h)
                wr.writerow(["assertion_id", "literal", "ochiai", "第一順位", "第二順位", "規則1～5分數", "best_rank", "worst_rank"])
                for r, b, w in rank(rows, True, score):
                    wr.writerow([r["assertion_id"], r["literal"], r["ochiai"], *score[r["assertion_id"]], b, w])
            frozen[f"{dom}/{case}/{f.name}"] = hashlib.sha256(f.read_bytes()).hexdigest()
        save(out / "info.json", {"group": group, "domain": dom, "case": case, "base": str(base_f)})
    save(P.OUT / ("frozen_llm.json" if use_llm else "frozen.json"), frozen)
    save(P.HERE / "llm" / "jobs_by_domain.json", jobs)
    print("排完", len(frozen), "個排名檔；LLM 題目", len(set(jobs.values())), "題")


if __name__ == "__main__":
    main()
