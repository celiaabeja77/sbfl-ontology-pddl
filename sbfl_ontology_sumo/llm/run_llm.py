# 【這支程式在做什麼】在學校主機跑：把 jobs/ 裡每一題問 Ollama，回答存到 llm_cache/。
# 已經有快取的題目不會再問。連不到 Ollama 就報錯停止，不改用別的服務。
# 每題存一個 JSON：題目全文、模型和參數、Ollama 的原始回應、解析後的答案、花幾秒、時間。
# 模型參數寫在每題的 jobs/*.json 裡（qwen3.5:27b、temperature 0、seed 42），這裡不改。
# 用法：python run_llm.py            （預設 http://localhost:11434）
#       OLLAMA_URL=http://主機:11434 python run_llm.py
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")


def ask(prompt, m):
    body = {"model": m["model"], "prompt": prompt, "stream": False, "format": "json", "think": m["think"],
            "options": {"temperature": m["temperature"], "seed": m["seed"], "num_ctx": m["num_ctx"]}}
    req = urllib.request.Request(URL + "/api/generate", json.dumps(body).encode("utf-8"),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1200) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    try:
        urllib.request.urlopen(URL + "/api/tags", timeout=10).read()
    except Exception as e:
        sys.exit(f"連不到 Ollama（{URL}）：{e}。請先啟動 Ollama 再跑，不會改用其他服務。")
    (HERE / "llm_cache").mkdir(exist_ok=True)
    for job in sorted((HERE / "jobs").glob("*.json")):
        j = json.loads(job.read_text(encoding="utf-8"))
        out = HERE / "llm_cache" / job.name
        if out.exists():
            continue
        t = time.time()
        raw = ask(j["prompt"], j["model"])
        try:
            parsed = json.loads(raw.get("response", ""))
        except json.JSONDecodeError:
            parsed = None
        out.write_text(json.dumps({"key": j["key"], "prompt": j["prompt"], "model": j["model"], "url": URL,
                                   "raw": raw, "parsed": parsed, "seconds": round(time.time() - t, 1),
                                   "time": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print(job.name, "完成", "（無法解析）" if parsed is None else "", flush=True)


if __name__ == "__main__":
    main()
