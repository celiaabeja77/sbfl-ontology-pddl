"""依序執行：Ontology 建構 → LLM 補充 → 推理重排（以上都不讀真值）→ 評估 → 報告。

  python run_all.py                    建構＋LLM（沒有快取的才呼叫 Ollama）＋重排＋評估＋報告
  python run_all.py --anonymize        另外跑匿名化版本（污染對照）
  python run_all.py --offline          只用 llm_cache/，不呼叫 LLM；缺快取就停止
  python run_all.py --no-llm           只跑非 LLM 流程（基準）
  python run_all.py --model phi4:14b   換模型（models.json 的 name 或 model tag）

所有程式固定 PYTHONHASHSEED=0（見 paths.py）。連不到 Ollama 時清楚報錯並停止，不會改用其他供應商。
"""
# 【這支程式在做什麼】整個實驗的總開關，依序執行其他程式：
#   1. ontology_build.py  從範例計畫學出 Ontology 草稿
#   2. llm_supplement.py  讓 LLM 補充草稿（A 命名、B 剔除）
#   3. rerank.py          用草稿重排 SBFL 的可疑名次
#   4. evaluate.py        對答案、算成績（只有這一步會讀正確答案）
#   5. make_report.py     把成績整理成 report.md
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paths import HASH_SEED  # noqa: E402


# 執行同資料夾的另一支程式。那支程式失敗就整個停下來，不會帶著壞掉的結果往下跑。
def run(script, *args):
    print(f"== {script} {' '.join(args)}", flush=True)
    # 固定雜湊種子（讓結果可以重現），並用 UTF-8 輸出中文
    env = dict(os.environ, PYTHONHASHSEED=HASH_SEED, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-B", str(HERE / script), *args], env=env)
    # returncode 不是 0 代表執行失敗
    if r.returncode:
        raise SystemExit(f"{script} 失敗（exit {r.returncode}），停止。")


# 讀取命令列選項，依序跑完整個流程。
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # --offline：只用存好的 LLM 回答，不連線
    ap.add_argument("--offline", action="store_true")
    # --anonymize：多跑一次匿名對照（名稱換成代號）
    ap.add_argument("--anonymize", action="store_true")
    # --no-llm：完全不用 LLM，只跑基準
    ap.add_argument("--no-llm", action="store_true")
    # --model／--base-url：換模型、換 Ollama 位址
    ap.add_argument("--model")
    ap.add_argument("--base-url")
    args = ap.parse_args()
    # 第 1 步：學 Ontology 草稿
    run("ontology_build.py")
    # 第 2 步：LLM 補充（加了 --no-llm 就跳過）
    if not args.no_llm:
        # 把使用者給的選項轉交給 llm_supplement.py
        extra = (["--offline"] if args.offline else []) + (["--model", args.model] if args.model else []) + \
                (["--base-url", args.base_url] if args.base_url else [])
        run("llm_supplement.py", *extra)
        # 匿名對照：名稱換成代號後再問一次
        if args.anonymize:
            run("llm_supplement.py", "--anonymize", *extra)
    # 第 3～5 步：重排 → 評估 → 報告
    run("rerank.py")
    run("evaluate.py")
    run("make_report.py")
    print("done")


if __name__ == "__main__":
    main()
