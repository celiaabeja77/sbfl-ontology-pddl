# 【這支程式在做什麼】檢查 LLM 的回答：有沒有解析成功、格式長怎樣、程式讀成什麼。不讀答案。
#   用法：python check_llm.py
import json
from pathlib import Path

import sumo_paths as P
import llm_map
from pddl_io import read_domain_vocab

seen = set()
for group, dom, case, domain, _, _ in P.all_cases():
    if dom in seen:
        continue
    seen.add(dom)
    vocab = read_domain_vocab(domain)
    f = P.LLM_CACHE / f"{llm_map.key(llm_map.prompt_of(vocab))}.json"
    print("\n==========", dom, f.name)
    if not f.exists():
        print("  沒有快取")
        continue
    rec = json.loads(f.read_text(encoding="utf-8"))
    raw = rec["raw"]
    print("  Ollama 回傳的欄位：", list(raw.keys()))
    print("  response 前 800 字：", repr(raw.get("response", ""))[:800])
    if raw.get("thinking"):
        print("  thinking 前 200 字：", repr(raw["thinking"])[:200])
    print("  解析成功嗎：", rec["parsed"] is not None)
    m = llm_map.from_cache(vocab)
    print("  程式讀成：關係", m["relations"])
    for a, v in list(m["actions"].items())[:4]:
        print("   ", a, v["kind"], {p: x["category"] for p, x in v["params"].items()})
