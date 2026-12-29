# 【這支程式在做什麼】把反例考題抄成原本程式讀得懂的格式。照搬 sbfl_ontology_test_fi/prepare.py。
# 只抄錯誤 Domain、計畫和題目。答案（case.json、diff.txt）不抄，排名時完全讀不到。
#
# 每題抄 6 條計畫：
#   S1、S2：fault_injection/output_negative_with_S 已經補好的成功計畫
#   S3、S4：這裡用同一個規則接著往下取（給「草稿用 4 條」那一組用）
#   N1、N2：反例計畫（只給 SBFL，不給草稿學）
# 【自己的設計】S3、S4 的挑法和 S1、S2 一樣：照 inject_faults.load_pool 的固定順序，
#   取最前面 4 條在錯誤 Domain 上跑得完、在正確 Domain 上也跑得完的參考計畫；前兩條必須和已補好的 S1、S2 相同。
#   用正確 Domain 只是為了確認參考計畫本身沒問題，不會寫進考題。
#
# 抄完的樣子（和 sbfl_ontology_test_fi/data 一樣）：
#   data/<domain>/cases/<案例>/domain.pddl
#   data/<domain>/traces/by_domain/<案例>/S1.plan …
#   data/<domain>/traces/inputs/problems/all/<案例>__S1.pddl …
#   data/<domain>/traces/selection.json   哪條計畫配哪個題目
import hashlib
import json
import shutil
import sys

import neg_paths as P

P.need_fi()
sys.path.insert(0, str(P.FI_ROOT))
from inject_faults import load_pool          # noqa: E402  正例用的同一個函式（固定順序）
from pddl_mini import load_domain, replay    # noqa: E402  正例用的同一個模擬器

sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731


def pick4(mutant, correct, pool):
    """照固定順序，取最前面 4 條在錯誤和正確 Domain 上都跑得完的參考計畫。"""
    out = []
    for pid, prob_path, prob, plan in pool:
        if replay(mutant, prob, plan).ok and replay(correct, prob, plan).ok:
            out.append((pid, prob_path))
            if len(out) == 4:
                break
    return out


def main():
    total, short = 0, []
    for dom_dir in sorted(p for p in P.FI_NEG.iterdir() if p.is_dir()):
        d = dom_dir.name
        cases = sorted(p for p in dom_dir.iterdir() if p.is_dir())
        src = P.SOURCES / d
        pool, correct = load_pool(src), load_domain(src / "domain.pddl")
        out, entries = P.DATA / d, []
        for c in cases:
            (out / "cases" / c.name).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(c / "domain.pddl", out / "cases" / c.name / "domain.pddl")
            tdir, pdir = out / "traces/by_domain" / c.name, out / "traces/inputs/problems/all"
            tdir.mkdir(parents=True, exist_ok=True)
            pdir.mkdir(parents=True, exist_ok=True)
            picks = pick4(load_domain(c / "domain.pddl"), correct, pool)
            # 前兩條一定要和 fault_injection 已補好的 S1、S2 一樣
            for i, (pid, prob_path) in enumerate(picks[:2], 1):
                if sha(src / "plans" / f"{pid}.plan") != sha(c / "traces" / f"S{i}.plan"):
                    raise SystemExit(f"{c.name}：S{i} 和 output_negative_with_S 不一樣，停止")
            if len(picks) < 4:
                short.append(f"{d}/{c.name}：只取到 {len(picks)} 條")
            for i, (pid, prob_path) in enumerate(picks, 1):
                shutil.copyfile(src / "plans" / f"{pid}.plan", tdir / f"S{i}.plan")
                shutil.copyfile(prob_path, pdir / f"{c.name}__S{i}.pddl")
            for t in ("N1", "N2"):
                shutil.copyfile(c / "traces" / f"{t}.plan", tdir / f"{t}.plan")
                shutil.copyfile(c / "traces" / f"{t}_problem.pddl", pdir / f"{c.name}__{t}.pddl")
            ids = [f"S{i}" for i in range(1, len(picks) + 1)] + ["N1", "N2"]
            entries.append({"domain": c.name, "traces": [{"trace_id": t, "problem_id": f"all_{c.name}__{t}"}
                                                         for t in ids],
                            "s_plan_ids": [pid for pid, _ in picks]})
        (out / "traces/selection.json").write_text(json.dumps({"domains": entries}, indent=1), encoding="utf-8")
        total += len(cases)
        print(d, len(cases), "案", flush=True)
    (P.DATA / "short.json").write_text(json.dumps(short, ensure_ascii=False, indent=1), encoding="utf-8")
    print("共", total, "案；S 不到 4 條：", short or "沒有")


if __name__ == "__main__":
    main()
