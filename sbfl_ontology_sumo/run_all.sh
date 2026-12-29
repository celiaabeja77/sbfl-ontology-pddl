#!/bin/bash
# 在學校主機一次跑完 LLM 版（做法 C）。
# 先：conda activate pddl，並確認 Ollama 開著、有 qwen3.5:27b。
# 連不到 Ollama 時，第 1 步會報錯停止，後面都不會跑。
set -e
cd "$(dirname "$0")"
echo "== 1. 問 LLM（已經有快取的題目會跳過）"
python llm/run_llm.py
echo "== 2. 排名（A、A2、C 一起排，不讀答案，排完鎖住）"
python rank_sumo.py --llm
echo "== 3. 對答案，寫到 results/report.md"
python evaluate_sumo.py
