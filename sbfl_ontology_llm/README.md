# SBFL＋Ontology 推理＋LLM 補充

流程與 `sbfl_ontology_code/` 相同（SBFL → Ontology 建構 → 推理重排 → 評估），只在 Ontology 建構階段加入 LLM：
子任務 A 為未命名狀態選名字，子任務 B（消融）檢查靜態前提是否多收。完整說明見 `results/report.md`。

## 需要

- Python 3.10 以上、`pip install macq==0.4.1`（LOCM）
- 整個專案資料夾（會讀 `experiments/`、`logistics_assertion_sbfl/` 的既有 SBFL 排名、`pddl_llm_pilot/config/models.json`）
- LLM 階段需要 Ollama 與模型（預設 `qwen3.5:27b`）

## 在學校主機跑真模型

```bash
ollama pull qwen3.5:27b
python3 sbfl_ontology_llm/run_all.py --anonymize
```

- 只有快取裡沒有的呼叫才會送到 Ollama；中斷後重跑會從快取接續。
- 連不到 Ollama 會直接報錯停止，不會改用其他供應商。
- 跑完把 `sbfl_ontology_llm/llm_cache/` 和 `sbfl_ontology_llm/results/` 帶回來。

## 用快取重現（不呼叫 LLM）

```bash
python sbfl_ontology_llm/run_all.py --anonymize --offline
```

**要用和實際呼叫 LLM 時相同的 Python 次版本。** 目前的 `llm_cache/` 是在學校主機用 Python 3.12 產生的；
在 Python 3.10 上 macq 的未命名狀態參數順序不同，prompt 跟著不同，`--offline` 會因為快取對不上而報錯停止（不會改呼叫 LLM）。

## 其他選項

| 指令 | 作用 |
|---|---|
| `run_all.py --no-llm` | 只跑非 LLM 基準 |
| `run_all.py --model phi4:14b` | 換模型（`models.json` 的 name 或 model tag） |
| `run_all.py --base-url http://主機:11434` | Ollama 不在本機時指定位址 |
| `llm_supplement.py --export-prompts [--anonymize]` | 只把 prompt 寫成文字檔，不呼叫 LLM |

## 檔案

- `results/Hxx/prompts/`、`prompts_anon/`：每次 LLM 呼叫的 prompt 全文（system、user、JSON schema）
- `results/Hxx/ontology_{base,llmA,llmB,llmAB}[_anon].json`、`llm_log[_anon].json`、`ranking_{method}.csv`、`reasoning.json`、`eval.json`
- `results/summary.json`、`summary_by_method.csv`、`per_case.csv`、`report.md`
- `llm_cache/`：每次呼叫一個 JSON（prompt 全文、模型、參數、原始回應、解析結果、時間）

所有程式固定 `PYTHONHASHSEED=0`：macq LOCM 的未命名狀態參數順序會隨雜湊種子改變，而 prompt 與快取都依賴這個順序。
