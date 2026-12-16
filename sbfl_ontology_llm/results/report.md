# SBFL＋Ontology 推理＋LLM 補充：Logistics 30 案報告

> **適用範圍**：只限 Logistics 的 30 個人工注入錯誤（每個 Domain 只錯一條 assertion），每案只有 4 條計畫，30 案實際只用到 7 組不同計畫。結果不能推論到其他領域、其他錯誤型態或其他計畫數量。

## 1. 方法

流程與 `sbfl_ontology_code/` 相同：SBFL（第 1 階段，直接讀既有排名）→ Ontology 建構（計畫書 4.4）→ 推理重排（計畫書 4.5，只重排 SBFL 最高分同分群組）。唯一差別是在 Ontology 建構階段加入 LLM：

- **子任務 A（LLM命名）**：非 LLM 方法「未命名」或「不確定」的 LOCM 狀態，每個呼叫一次 LLM，選 predicate 與參數順序，或判定不對應任何 predicate。答案須通過程式驗證：predicate 存在、元數＝1＋狀態參數數、arg_order 為合法排列、投票表 false 票為 0、被追蹤物件位置與同 sort 已命名狀態一致、平手時在平手名單內、有刪去法候選時在候選內。通過的狀態 status 改為 `LLM命名`；靜態 predicate 集合仍用非 LLM 命名結果計算。
- **子任務 B（消融，LLM剔除）**：每個有「靜態」前提的動作呼叫一次，LLM 對每條靜態前提回答 keep／drop；drop 的條目 status 改為 `LLM剔除`、不轉成約束；沒提到的一律 keep。LLM 不能新增條件。
- LLM 不能改動非 LLM 已確定的條目（已命名、靜態）；程式在寫出每個 Ontology 前檢查這點。
- 推理規則：所有 Ontology 版本都用規則 1～5（規則 5 = 刪除規則）；`base_r14` 為規則 1～4，作為和舊報告的連續性對照。約束可用的 status：base 系列 {已命名, 靜態}；llmA、llmAB 再加 `LLM命名`；`LLM剔除` 一律不用。

**LLM 看到的資訊**：錯誤 Domain 的 `:types`／`:predicates`（名稱、參數、型別）與動作名稱、`:parameters`；4 條計畫的動作序列（標成 plan 1～4，不標成功或失敗）；由 problem `:init`／`:goal` 推得的已知事實（每個狀態 3～5 個出現實例）；非 LLM Ontology 的 LOCM 狀態、sort、param_sorts、狀態出現的（動作, 參數位置）start／end、投票表、平手、刪去法候選、同 sort 已命名狀態與被追蹤位置、元數相符的候選 predicate；子任務 B 另有該動作的執行實例、靜態前提與支持次數、LOCM 已命名的該動作條目。

**LLM 沒看到的資訊**：錯誤 Domain 的 precondition／effect、正確 Domain、`*.trace.json`、`case_manifest.json`、SBFL 排名或分數、哪個動作可能有錯、哪些計畫失敗。所有 prompt 全文在 `results/Hxx/prompts/`（匿名版在 `prompts_anon/`）。

**模型**：`qwen3.5:27b`，temperature 0、seed 42、think False（`pddl_llm_pilot/config/models.json`），Ollama `/api/chat`，以 JSON schema 強制結構化輸出；呼叫位址 http://localhost:11434。

**雜湊種子**：macq LOCM 內部的 set 使未命名狀態的參數順序隨 Python 雜湊種子改變；本資料夾固定 `PYTHONHASHSEED=0`。舊的 `sbfl_ontology_code` 沒有固定，因此 `ontology_base.json` 與舊 `ontology.json` 只有未命名狀態的參數順序可能不同；已命名、靜態條目、狀態名稱與 status、排名完全相同（見第 9 節）。同一個種子在不同 Python 次版本的雜湊實作不同（實測 3.10 與 3.12 的參數順序不同），prompt 與快取 key 也跟著不同，所以 `--offline` 重現要用和實際呼叫 LLM 時相同的 Python 次版本。

## 2. 主表（全部 30 案）

| 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 平均期望名次 | 最高分群組平均大小 | 錯誤在最高分群組 |
|---|---|---|---|---|---|
| SBFL-only | 0/0/1 | 30/30/30 | 11.28 | 21.57 | 30/30 |
| 規則1～4（非LLM，舊 plan） | 8/9/10 | 17/27/28 | 9.13 | 5.43 | 17/30 |
| 規則1～5（非LLM，舊 plan_del） | 13/21/22 | 25/28/29 | 4.30 | 2.97 | 25/30 |
| 規則1～5＋LLM命名 | 1/13/22 | 22/24/27 | 5.18 | 3.57 | 22/30 |
| 規則1～5＋LLM剔除靜態 | 14/16/17 | 23/28/30 | 5.83 | 4.77 | 23/30 |
| 規則1～5＋LLM命名＋剔除 | 3/9/17 | 19/23/28 | 6.72 | 4.57 | 19/30 |
| 規則1～5＋LLM命名（匿名） | 1/13/22 | 22/24/27 | 5.18 | 3.57 | 22/30 |
| 規則1～5＋LLM剔除靜態（匿名） | 11/14/15 | 24/28/30 | 6.65 | 6.60 | 24/30 |
| 規則1～5＋LLM命名＋剔除（匿名） | 3/9/15 | 17/21/28 | 7.53 | 4.57 | 17/30 |

- Strict 取同分區間最差名次、Tie-aware 取最佳名次、期望名次為區間中點；30 案的錯誤都在候選集中（候選含每個動作的 add effect 空位），所以「錯誤在候選集中」的數字與全部 30 案相同。
- 規則 1～5（非 LLM）相對 SBFL-only：變好 22 案、變差 5 案（H26, H38, H40, H53, H54）。
- 規則1～5＋LLM命名 相對規則 1～5（非 LLM）：變好 0 案、變差 18 案（H08, H15, H21, H23, H25, H26, H28, H29, H35, H36, H38, H40, H42, H44, H45, H46, H47, H50）。
- 規則1～5＋LLM剔除靜態 相對規則 1～5（非 LLM）：變好 6 案（H48, H49, H51, H52, H53, H54）、變差 5 案（H32, H33, H34, H35, H55）。
- 規則1～5＋LLM命名＋剔除 相對規則 1～5（非 LLM）：變好 6 案（H48, H49, H51, H52, H53, H54）、變差 22 案（H08, H15, H21, H23, H25, H26, H28, H29, H32, H33, H34, H35, H36, H38, H40, H42, H44, H45, H46, H47, H50, H55）。
- 規則1～5＋LLM命名（匿名） 相對規則 1～5（非 LLM）：變好 0 案、變差 18 案（H08, H15, H21, H23, H25, H26, H28, H29, H35, H36, H38, H40, H42, H44, H45, H46, H47, H50）。
- 規則1～5＋LLM剔除靜態（匿名） 相對規則 1～5（非 LLM）：變好 4 案（H34, H51, H52, H54）、變差 7 案（H35, H36, H42, H47, H48, H49, H55）。
- 規則1～5＋LLM命名＋剔除（匿名） 相對規則 1～5（非 LLM）：變好 4 案（H34, H51, H52, H54）、變差 21 案（H08, H15, H21, H23, H25, H26, H28, H29, H35, H36, H38, H40, H42, H44, H45, H46, H47, H48, H49, H50, H55）。

## 3. 依錯誤類型

| 類型 | 案例數 | 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 平均期望名次 | 最高分群組平均大小 | 錯誤在最高分群組 |
|---|---|---|---|---|---|---|---|
| 新增 | 14 | SBFL-only | 0/0/0 | 14/14/14 | 13.57 | 26.14 | 14 |
| 新增 | 14 | 規則1～4（非LLM，舊 plan） | 0/0/0 | 4/11/12 | 14.57 | 7.14 | 4 |
| 新增 | 14 | 規則1～5（非LLM，舊 plan_del） | 4/11/11 | 12/12/13 | 4.71 | 2.86 | 12 |
| 新增 | 14 | 規則1～5＋LLM命名 | 0/9/11 | 12/12/13 | 5.11 | 3.64 | 12 |
| 新增 | 14 | 規則1～5＋LLM剔除靜態 | 5/6/6 | 10/12/14 | 8.00 | 6.71 | 10 |
| 新增 | 14 | 規則1～5＋LLM命名＋剔除 | 2/5/6 | 9/11/14 | 8.39 | 5.79 | 9 |
| 新增 | 14 | 規則1～5＋LLM命名（匿名） | 0/9/11 | 12/12/13 | 5.11 | 3.64 | 12 |
| 新增 | 14 | 規則1～5＋LLM剔除靜態（匿名） | 3/5/5 | 11/12/14 | 8.96 | 9.07 | 11 |
| 新增 | 14 | 規則1～5＋LLM命名＋剔除（匿名） | 2/5/5 | 8/10/14 | 9.36 | 5.86 | 8 |
| 刪除 | 3 | SBFL-only | 0/0/0 | 3/3/3 | 10.67 | 20.33 | 3 |
| 刪除 | 3 | 規則1～4（非LLM，舊 plan） | 3/3/3 | 3/3/3 | 1.00 | 1.00 | 3 |
| 刪除 | 3 | 規則1～5（非LLM，舊 plan_del） | 3/3/3 | 3/3/3 | 1.00 | 1.00 | 3 |
| 刪除 | 3 | 規則1～5＋LLM命名 | 0/1/3 | 3/3/3 | 2.67 | 4.33 | 3 |
| 刪除 | 3 | 規則1～5＋LLM剔除靜態 | 3/3/3 | 3/3/3 | 1.00 | 1.00 | 3 |
| 刪除 | 3 | 規則1～5＋LLM命名＋剔除 | 0/1/3 | 3/3/3 | 2.67 | 4.33 | 3 |
| 刪除 | 3 | 規則1～5＋LLM命名（匿名） | 0/1/3 | 3/3/3 | 2.67 | 4.33 | 3 |
| 刪除 | 3 | 規則1～5＋LLM剔除靜態（匿名） | 3/3/3 | 3/3/3 | 1.00 | 1.00 | 3 |
| 刪除 | 3 | 規則1～5＋LLM命名＋剔除（匿名） | 0/1/3 | 3/3/3 | 2.67 | 4.33 | 3 |
| 替換 | 13 | SBFL-only | 0/0/1 | 13/13/13 | 8.96 | 16.92 | 13 |
| 替換 | 13 | 規則1～4（非LLM，舊 plan） | 5/6/7 | 10/13/13 | 5.15 | 4.62 | 10 |
| 替換 | 13 | 規則1～5（非LLM，舊 plan_del） | 6/7/8 | 10/13/13 | 4.62 | 3.54 | 10 |
| 替換 | 13 | 規則1～5＋LLM命名 | 1/3/8 | 7/9/11 | 5.85 | 3.31 | 7 |
| 替換 | 13 | 規則1～5＋LLM剔除靜態 | 6/7/8 | 10/13/13 | 4.62 | 3.54 | 10 |
| 替換 | 13 | 規則1～5＋LLM命名＋剔除 | 1/3/8 | 7/9/11 | 5.85 | 3.31 | 7 |
| 替換 | 13 | 規則1～5＋LLM命名（匿名） | 1/3/8 | 7/9/11 | 5.85 | 3.31 | 7 |
| 替換 | 13 | 規則1～5＋LLM剔除靜態（匿名） | 5/6/7 | 10/13/13 | 5.46 | 5.23 | 10 |
| 替換 | 13 | 規則1～5＋LLM命名＋剔除（匿名） | 1/3/7 | 6/8/11 | 6.69 | 3.23 | 6 |

## 4. 變好、變差的案例

### 4.1 規則 1～5（非 LLM）相對 SBFL-only

- H26（替換，`LOAD-TRUCK.effect[2]`）：1～23（12.0）→ 2～23（12.5）
- H38（替換，`DRIVE-TRUCK.effect[2]`）：1～15（8.0）→ 2～15（8.5）
- H40（替換，`LOAD-TRUCK.effect[2]`）：1～23（12.0）→ 2～23（12.5）
- H53（新增，`LOAD-TRUCK.effect[3]`）：1～39（20.0）→ 5～39（22.0）
- H54（新增，`UNLOAD-TRUCK.effect[3]`）：1～39（20.0）→ 6～39（22.5）
- 變好的 22 案：H21, H23, H25, H29, H32, H33, H34, H35, H36, H41, H42, H43, H44, H45, H46, H47, H48, H49, H50, H51, H52, H55。排名與舊 `plan_del` 相同，變差原因的分析見 `sbfl_ontology_code/results/report.md` 第 5 節。

### 4.2 規則1～5＋LLM命名 相對規則 1～5（非 LLM）

- **H08**（替換，`DRIVE-TRUCK.precondition[5]`）變差：1～7（4.0）→ 2～7（4.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H15**（替換，`LOAD-TRUCK.precondition[5]`）變差：1～5（3.0）→ 2～5（3.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H21**（刪除，`LOAD-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H23**（刪除，`DRIVE-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
- **H25**（刪除，`UNLOAD-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H26**（替換，`LOAD-TRUCK.effect[2]`）變差：2～23（12.5）→ 6～23（14.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H28**（替換，`UNLOAD-TRUCK.precondition[5]`）變差：1～23（12.0）→ 5～23（14.0）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H29**（替換，`LOAD-TRUCK.effect[1]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H35**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H36**（新增，`DRIVE-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H38**（替換，`DRIVE-TRUCK.effect[2]`）變差：2～15（8.5）→ 4～15（9.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
- **H40**（替換，`LOAD-TRUCK.effect[2]`）變差：2～23（12.5）→ 6～23（14.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H42**（替換，`UNLOAD-TRUCK.precondition[3]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H44**（替換，`LOAD-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H45**（替換，`UNLOAD-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H46**（替換，`DRIVE-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H47**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H50**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）

### 4.3 規則1～5＋LLM剔除靜態 相對規則 1～5（非 LLM）

- **H32**（新增，`DRIVE-TRUCK.effect[3]`）變差：1～2（1.5）→ 2～19（10.5）；錯誤條目 Ontology 分數 2 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (in-city ?loc-from ?city) 動作後仍成立 → `DRIVE-TRUCK.effect[3]`（錯誤條目）
- **H33**（新增，`DRIVE-TRUCK.effect[3]`）變差：1～2（1.5）→ 2～19（10.5）；錯誤條目 Ontology 分數 2 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (in-city ?loc-to ?city) 動作後仍成立 → `DRIVE-TRUCK.effect[3]`（錯誤條目）
- **H34**（新增，`FLY-AIRPLANE.effect[3]`）變差：1～3（2.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (airport ?loc-to) 動作後仍成立 → `FLY-AIRPLANE.effect[3]`（錯誤條目）
- **H35**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 2 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (obj ?obj) 動作後仍成立 → `LOAD-TRUCK.effect[3]`（錯誤條目）
- **H48**（新增，`UNLOAD-TRUCK.effect[3]`）變好：1～3（2.0）→ 1～2（1.5）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H49**（新增，`UNLOAD-AIRPLANE.effect[3]`）變好：1～3（2.0）→ 1～1（1.0）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H51**（新增，`UNLOAD-TRUCK.effect[3]`）變好：1～8（4.5）→ 1～6（3.5）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H52**（新增，`UNLOAD-AIRPLANE.effect[3]`）變好：1～3（2.0）→ 1～1（1.0）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H53**（新增，`LOAD-TRUCK.effect[3]`）變好：5～39（22.0）→ 4～39（21.5）；錯誤條目 Ontology 分數 0 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H54**（新增，`UNLOAD-TRUCK.effect[3]`）變好：6～39（22.5）→ 5～39（22.0）；錯誤條目 Ontology 分數 0 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H55**（新增，`UNLOAD-AIRPLANE.effect[3]`）變差：1～3（2.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (airport ?loc) 動作後仍成立 → `UNLOAD-AIRPLANE.effect[3]`（錯誤條目）

### 4.4 規則1～5＋LLM命名＋剔除 相對規則 1～5（非 LLM）

- **H08**（替換，`DRIVE-TRUCK.precondition[5]`）變差：1～7（4.0）→ 2～7（4.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H15**（替換，`LOAD-TRUCK.precondition[5]`）變差：1～5（3.0）→ 2～5（3.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H21**（刪除，`LOAD-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H23**（刪除，`DRIVE-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
- **H25**（刪除，`UNLOAD-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H26**（替換，`LOAD-TRUCK.effect[2]`）變差：2～23（12.5）→ 6～23（14.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H28**（替換，`UNLOAD-TRUCK.precondition[5]`）變差：1～23（12.0）→ 5～23（14.0）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H29**（替換，`LOAD-TRUCK.effect[1]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H32**（新增，`DRIVE-TRUCK.effect[3]`）變差：1～2（1.5）→ 2～19（10.5）；錯誤條目 Ontology 分數 2 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (in-city ?loc-from ?city) 動作後仍成立 → `DRIVE-TRUCK.effect[3]`（錯誤條目）
- **H33**（新增，`DRIVE-TRUCK.effect[3]`）變差：1～2（1.5）→ 2～19（10.5）；錯誤條目 Ontology 分數 2 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (in-city ?loc-to ?city) 動作後仍成立 → `DRIVE-TRUCK.effect[3]`（錯誤條目）
- **H34**（新增，`FLY-AIRPLANE.effect[3]`）變差：1～3（2.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (airport ?loc-to) 動作後仍成立 → `FLY-AIRPLANE.effect[3]`（錯誤條目）
- **H35**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 5～24（14.5）；錯誤條目 Ontology 分數 2 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (obj ?obj) 動作後仍成立 → `LOAD-TRUCK.effect[3]`（錯誤條目）
- **H36**（新增，`DRIVE-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H38**（替換，`DRIVE-TRUCK.effect[2]`）變差：2～15（8.5）→ 4～15（9.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
- **H40**（替換，`LOAD-TRUCK.effect[2]`）變差：2～23（12.5）→ 6～23（14.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H42**（替換，`UNLOAD-TRUCK.precondition[3]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H44**（替換，`LOAD-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H45**（替換，`UNLOAD-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H46**（替換，`DRIVE-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H47**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H48**（新增，`UNLOAD-TRUCK.effect[3]`）變好：1～3（2.0）→ 1～2（1.5）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H49**（新增，`UNLOAD-AIRPLANE.effect[3]`）變好：1～3（2.0）→ 1～1（1.0）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H50**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H51**（新增，`UNLOAD-TRUCK.effect[3]`）變好：1～8（4.5）→ 1～6（3.5）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H52**（新增，`UNLOAD-AIRPLANE.effect[3]`）變好：1～3（2.0）→ 1～1（1.0）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H53**（新增，`LOAD-TRUCK.effect[3]`）變好：5～39（22.0）→ 4～39（21.5）；錯誤條目 Ontology 分數 0 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H54**（新增，`UNLOAD-TRUCK.effect[3]`）變好：6～39（22.5）→ 5～39（22.0）；錯誤條目 Ontology 分數 0 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H55**（新增，`UNLOAD-AIRPLANE.effect[3]`）變差：1～3（2.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (airport ?loc) 動作後仍成立 → `UNLOAD-AIRPLANE.effect[3]`（錯誤條目）

### 4.5 規則1～5＋LLM命名（匿名） 相對規則 1～5（非 LLM）

- **H08**（替換，`DRIVE-TRUCK.precondition[5]`）變差：1～7（4.0）→ 2～7（4.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H15**（替換，`LOAD-TRUCK.precondition[5]`）變差：1～5（3.0）→ 2～5（3.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H21**（刪除，`LOAD-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H23**（刪除，`DRIVE-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
- **H25**（刪除，`UNLOAD-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H26**（替換，`LOAD-TRUCK.effect[2]`）變差：2～23（12.5）→ 6～23（14.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H28**（替換，`UNLOAD-TRUCK.precondition[5]`）變差：1～23（12.0）→ 5～23（14.0）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H29**（替換，`LOAD-TRUCK.effect[1]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H35**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H36**（新增，`DRIVE-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H38**（替換，`DRIVE-TRUCK.effect[2]`）變差：2～15（8.5）→ 4～15（9.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
- **H40**（替換，`LOAD-TRUCK.effect[2]`）變差：2～23（12.5）→ 6～23（14.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H42**（替換，`UNLOAD-TRUCK.precondition[3]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H44**（替換，`LOAD-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H45**（替換，`UNLOAD-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H46**（替換，`DRIVE-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H47**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
- **H50**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）

### 4.6 規則1～5＋LLM剔除靜態（匿名） 相對規則 1～5（非 LLM）

- **H34**（新增，`FLY-AIRPLANE.effect[3]`）變好：1～3（2.0）→ 1～1（1.0）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H35**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 2 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (obj ?obj) 動作後仍成立 → `LOAD-TRUCK.effect[3]`（錯誤條目）
- **H36**（新增，`DRIVE-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～16（8.5）；錯誤條目 Ontology 分數 2 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (truck ?truck) 動作後仍成立 → `DRIVE-TRUCK.effect[3]`（錯誤條目）
- **H42**（替換，`UNLOAD-TRUCK.precondition[3]`）變差：1～1（1.0）→ 1～23（12.0）；錯誤條目 Ontology 分數 2 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc) → `UNLOAD-TRUCK.precondition[3]`（錯誤條目）
- **H47**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～16（8.5）；錯誤條目 Ontology 分數 2 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (truck ?truck) 動作後仍成立 → `LOAD-TRUCK.effect[3]`（錯誤條目）
- **H48**（新增，`UNLOAD-TRUCK.effect[3]`）變差：1～3（2.0）→ 3～32（17.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (obj ?obj) 動作後仍成立 → `UNLOAD-TRUCK.effect[3]`（錯誤條目）
- **H49**（新增，`UNLOAD-AIRPLANE.effect[3]`）變差：1～3（2.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (airplane ?airplane) 動作後仍成立 → `UNLOAD-AIRPLANE.effect[3]`（錯誤條目）
- **H51**（新增，`UNLOAD-TRUCK.effect[3]`）變好：1～8（4.5）→ 1～6（3.5）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H52**（新增，`UNLOAD-AIRPLANE.effect[3]`）變好：1～3（2.0）→ 1～1（1.0）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H54**（新增，`UNLOAD-TRUCK.effect[3]`）變好：6～39（22.5）→ 5～39（22.0）；錯誤條目 Ontology 分數 0 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H55**（新增，`UNLOAD-AIRPLANE.effect[3]`）變差：1～3（2.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (airport ?loc) 動作後仍成立 → `UNLOAD-AIRPLANE.effect[3]`（錯誤條目）

### 4.7 規則1～5＋LLM命名＋剔除（匿名） 相對規則 1～5（非 LLM）

- **H08**（替換，`DRIVE-TRUCK.precondition[5]`）變差：1～7（4.0）→ 2～7（4.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H15**（替換，`LOAD-TRUCK.precondition[5]`）變差：1～5（3.0）→ 2～5（3.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H21**（刪除，`LOAD-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H23**（刪除，`DRIVE-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H25**（刪除，`UNLOAD-TRUCK.add_effect_slot`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H26**（替換，`LOAD-TRUCK.effect[2]`）變差：2～23（12.5）→ 6～23（14.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H28**（替換，`UNLOAD-TRUCK.precondition[5]`）變差：1～23（12.0）→ 5～23（14.0）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H29**（替換，`LOAD-TRUCK.effect[1]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H34**（新增，`FLY-AIRPLANE.effect[3]`）變好：1～3（2.0）→ 1～1（1.0）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H35**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 5～24（14.5）；錯誤條目 Ontology 分數 2 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
  - …另有 1 條，見 `results/H35/reasoning.json`
- **H36**（新增，`DRIVE-TRUCK.effect[3]`）變差：1～1（1.0）→ 4～16（10.0）；錯誤條目 Ontology 分數 2 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
  - …另有 1 條，見 `results/H36/reasoning.json`
- **H38**（替換，`DRIVE-TRUCK.effect[2]`）變差：2～15（8.5）→ 4～15（9.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H40**（替換，`LOAD-TRUCK.effect[2]`）變差：2～23（12.5）→ 6～23（14.5）；錯誤條目 Ontology 分數 0 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H42**（替換，`UNLOAD-TRUCK.precondition[3]`）變差：1～1（1.0）→ 4～23（13.5）；錯誤條目 Ontology 分數 2 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc) → `UNLOAD-TRUCK.precondition[3]`（錯誤條目）
- **H44**（替換，`LOAD-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H45**（替換，`UNLOAD-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～5（3.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H46**（替換，`DRIVE-TRUCK.effect[2]`）變差：1～1（1.0）→ 1～4（2.5）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H47**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 3～16（9.5）；錯誤條目 Ontology 分數 2 → 0。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
  - …另有 1 條，見 `results/H47/reasoning.json`
- **H48**（新增，`UNLOAD-TRUCK.effect[3]`）變差：1～3（2.0）→ 3～32（17.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (obj ?obj) 動作後仍成立 → `UNLOAD-TRUCK.effect[3]`（錯誤條目）
- **H49**（新增，`UNLOAD-AIRPLANE.effect[3]`）變差：1～3（2.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (airplane ?airplane) 動作後仍成立 → `UNLOAD-AIRPLANE.effect[3]`（錯誤條目）
- **H50**（新增，`LOAD-TRUCK.effect[3]`）變差：1～1（1.0）→ 1～3（2.0）；錯誤條目 Ontology 分數 2 → 2。
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-TRUCK.precondition[3]`（其他候選）
  - 新增約束【LLM命名】：(3) 找不到對應的 add → add effect 空位｜add effect (airport ?loc-to) → `DRIVE-TRUCK.add_effect_slot`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-from) → `FLY-AIRPLANE.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (location ?loc-to) → `FLY-AIRPLANE.precondition[3]`（其他候選）
- **H51**（新增，`UNLOAD-TRUCK.effect[3]`）變好：1～8（4.5）→ 1～6（3.5）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H52**（新增，`UNLOAD-AIRPLANE.effect[3]`）變好：1～3（2.0）→ 1～1（1.0）；錯誤條目 Ontology 分數 4 → 4。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H54**（新增，`UNLOAD-TRUCK.effect[3]`）變好：6～39（22.5）→ 5～39（22.0）；錯誤條目 Ontology 分數 0 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
- **H55**（新增，`UNLOAD-AIRPLANE.effect[3]`）變差：1～3（2.0）→ 1～24（12.5）；錯誤條目 Ontology 分數 4 → 0。
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc-from) → `DRIVE-TRUCK.precondition[2]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `LOAD-TRUCK.precondition[3]`（其他候選）
  - 少了約束【靜態】：(2) 疑似替換｜precondition (airport ?loc) → `UNLOAD-AIRPLANE.precondition[3]`（其他候選）
  - 少了約束【靜態】：(5) 刪除規則：學到動作後仍成立，Domain 卻刪除｜delete effect (airport ?loc) 動作後仍成立 → `UNLOAD-AIRPLANE.effect[3]`（錯誤條目）

## 5. Ontology 品質

| 版本 | 全部 P | 全部 R | 動態 P | 動態 R | 靜態 P | 靜態 R | 學出條數 |
|---|---|---|---|---|---|---|---|
| 非 LLM（plan_4.4） | 67.8% | 93.7% | 61.2% | 94.5% | 76.6% | 92.9% | 1784 |
| ＋LLM命名 | 69.8% | 93.7% | 72.7% | 94.5% | 67.1% | 92.9% | 1784 |
| ＋LLM命名（匿名） | 69.8% | 93.7% | 72.7% | 94.5% | 67.1% | 92.9% | 1784 |
| ＋LLM剔除靜態 | 66.3% | 77.4% | 61.2% | 94.5% | 77.2% | 59.5% | 1506 |
| ＋LLM剔除（匿名） | 62.9% | 62.6% | 61.2% | 94.5% | 69.3% | 29.0% | 1284 |
| ＋兩者 | 68.7% | 80.2% | 72.7% | 94.5% | 63.4% | 65.2% | 1506 |
| ＋兩者（匿名） | 65.7% | 65.3% | 72.7% | 94.5% | 51.4% | 34.8% | 1284 |

- 學出的字面與正確 Domain 同一動作、同一部位比對；未命名與參數缺失的條目算學錯；`LLM剔除` 的條目已從模型移除，不計入。

| 版本 | 狀態數 | 非 LLM 確定命名（正確） | LLM 命名（正確） | 仍未命名 | 其中 LLM 答 no_predicate | 其中 LLM 答案驗證失敗 |
|---|---|---|---|---|---|---|
| 非 LLM（plan_4.4） | 310 | 224（171） | 0（0） | 86 | 0 | 0 |
| ＋LLM命名 | 310 | 224（171） | 18（0） | 68 | 67 | 1 |
| ＋LLM命名（匿名） | 310 | 224（171） | 18（0） | 68 | 42 | 26 |
| ＋LLM剔除靜態 | 310 | 224（171） | 0（0） | 86 | 0 | 0 |
| ＋LLM剔除（匿名） | 310 | 224（171） | 0（0） | 86 | 0 | 0 |
| ＋兩者 | 310 | 224（171） | 18（0） | 68 | 67 | 1 |
| ＋兩者（匿名） | 310 | 224（171） | 18（0） | 68 | 42 | 26 |

- ＋LLM命名 的 LLM 命名依 confidence：high 0/18 正確
- ＋LLM命名（匿名） 的 LLM 命名依 confidence：high 0/18 正確
- ＋兩者 的 LLM 命名依 confidence：high 0/18 正確
- ＋兩者（匿名） 的 LLM 命名依 confidence：high 0/18 正確
- 命名正確的定義（沿用舊版）：該狀態在所有動作產生的字面都在正確 Domain 的同一部位。

**子任務 B：剔除靜態條件的正確率**

| 版本 | 靜態條件 | 正確 Domain 沒有的 | 剔除 | 剔除且正確 Domain 確實沒有 | 剔除 precision | 剔除 recall | 誤刪 |
|---|---|---|---|---|---|---|---|
| ＋LLM剔除靜態 | 630 | 104 | 278 | 68 | 24.5% | 65.4% | 210 |
| ＋LLM剔除（匿名） | 630 | 104 | 500 | 98 | 19.6% | 94.2% | 402 |
| ＋兩者 | 630 | 104 | 278 | 68 | 24.5% | 65.4% | 210 |
| ＋兩者（匿名） | 630 | 104 | 500 | 98 | 19.6% | 94.2% | 402 |

- ＋LLM剔除靜態 誤刪（正確 Domain 有、卻被剔除）：`fly-airplane (airport ?loc-from)`（30 案）、`fly-airplane (airport ?loc-to)`（30 案）、`load-airplane (location ?loc)`（18 案）、`load-airplane (obj ?obj)`（18 案）、`load-truck (obj ?obj)`（18 案）、`unload-airplane (obj ?obj)`（18 案）、`unload-truck (obj ?obj)`（18 案）、`unload-truck (truck ?truck)`（18 案）、`drive-truck (in-city ?loc-from ?city)`（16 案）、`drive-truck (in-city ?loc-to ?city)`（16 案）、`drive-truck (location ?loc-from)`（4 案）、`drive-truck (location ?loc-to)`（4 案）、`drive-truck (truck ?truck)`（2 案）
- ＋LLM剔除靜態 剔除正確（正確 Domain 確實沒有）：`load-airplane (airport ?loc)`（30 案）、`unload-airplane (airport ?loc)`（30 案）、`drive-truck (airport ?loc-from)`（4 案）、`load-truck (airport ?loc)`（4 案）
- ＋LLM剔除靜態 該剔除卻保留：`fly-airplane (location ?loc-from)`（18 案）、`fly-airplane (location ?loc-to)`（18 案）
- ＋LLM剔除（匿名） 誤刪（正確 Domain 有、卻被剔除）：`unload-airplane (airplane ?airplane)`（29 案）、`fly-airplane (airport ?loc-from)`（26 案）、`fly-airplane (airport ?loc-to)`（26 案）、`unload-truck (obj ?obj)`（26 案）、`unload-truck (truck ?truck)`（26 案）、`unload-airplane (obj ?obj)`（25 案）、`drive-truck (city ?city)`（23 案）、`drive-truck (in-city ?loc-from ?city)`（23 案）、`drive-truck (in-city ?loc-to ?city)`（23 案）、`drive-truck (truck ?truck)`（23 案）、`load-truck (obj ?obj)`（21 案）、`load-truck (truck ?truck)`（21 案）、`drive-truck (location ?loc-from)`（18 案）、`drive-truck (location ?loc-to)`（18 案）、`load-airplane (location ?loc)`（18 案）、`load-truck (location ?loc)`（18 案）、`unload-airplane (location ?loc)`（18 案）、`unload-truck (location ?loc)`（18 案）、`fly-airplane (airplane ?airplane)`（2 案）
- ＋LLM剔除（匿名） 剔除正確（正確 Domain 確實沒有）：`unload-airplane (airport ?loc)`（29 案）、`load-airplane (airport ?loc)`（26 案）、`fly-airplane (location ?loc-from)`（18 案）、`fly-airplane (location ?loc-to)`（18 案）、`load-truck (airport ?loc)`（4 案）、`drive-truck (airport ?loc-from)`（3 案）
- ＋LLM剔除（匿名） 該剔除卻保留：`load-airplane (airport ?loc)`（4 案）、`drive-truck (airport ?loc-from)`（1 案）、`unload-airplane (airport ?loc)`（1 案）
- ＋兩者 誤刪（正確 Domain 有、卻被剔除）：`fly-airplane (airport ?loc-from)`（30 案）、`fly-airplane (airport ?loc-to)`（30 案）、`load-airplane (location ?loc)`（18 案）、`load-airplane (obj ?obj)`（18 案）、`load-truck (obj ?obj)`（18 案）、`unload-airplane (obj ?obj)`（18 案）、`unload-truck (obj ?obj)`（18 案）、`unload-truck (truck ?truck)`（18 案）、`drive-truck (in-city ?loc-from ?city)`（16 案）、`drive-truck (in-city ?loc-to ?city)`（16 案）、`drive-truck (location ?loc-from)`（4 案）、`drive-truck (location ?loc-to)`（4 案）、`drive-truck (truck ?truck)`（2 案）
- ＋兩者 剔除正確（正確 Domain 確實沒有）：`load-airplane (airport ?loc)`（30 案）、`unload-airplane (airport ?loc)`（30 案）、`drive-truck (airport ?loc-from)`（4 案）、`load-truck (airport ?loc)`（4 案）
- ＋兩者 該剔除卻保留：`fly-airplane (location ?loc-from)`（18 案）、`fly-airplane (location ?loc-to)`（18 案）
- ＋兩者（匿名） 誤刪（正確 Domain 有、卻被剔除）：`unload-airplane (airplane ?airplane)`（29 案）、`fly-airplane (airport ?loc-from)`（26 案）、`fly-airplane (airport ?loc-to)`（26 案）、`unload-truck (obj ?obj)`（26 案）、`unload-truck (truck ?truck)`（26 案）、`unload-airplane (obj ?obj)`（25 案）、`drive-truck (city ?city)`（23 案）、`drive-truck (in-city ?loc-from ?city)`（23 案）、`drive-truck (in-city ?loc-to ?city)`（23 案）、`drive-truck (truck ?truck)`（23 案）、`load-truck (obj ?obj)`（21 案）、`load-truck (truck ?truck)`（21 案）、`drive-truck (location ?loc-from)`（18 案）、`drive-truck (location ?loc-to)`（18 案）、`load-airplane (location ?loc)`（18 案）、`load-truck (location ?loc)`（18 案）、`unload-airplane (location ?loc)`（18 案）、`unload-truck (location ?loc)`（18 案）、`fly-airplane (airplane ?airplane)`（2 案）
- ＋兩者（匿名） 剔除正確（正確 Domain 確實沒有）：`unload-airplane (airport ?loc)`（29 案）、`load-airplane (airport ?loc)`（26 案）、`fly-airplane (location ?loc-from)`（18 案）、`fly-airplane (location ?loc-to)`（18 案）、`load-truck (airport ?loc)`（4 案）、`drive-truck (airport ?loc-from)`（3 案）
- ＋兩者（匿名） 該剔除卻保留：`load-airplane (airport ?loc)`（4 案）、`drive-truck (airport ?loc-from)`（1 案）、`unload-airplane (airport ?loc)`（1 案）

## 6. 污染對照（匿名化）

匿名化版本把 predicate、動作、型別、物件、參數全部換成無意義代號（`pr*`、`act*`、`ty*`、`o*`、`?v*`，編號以固定種子打亂），其他輸入完全相同；送出前檢查 prompt 中沒有任何原名或領域字詞，LLM 回答後再映射回原名。代號不用 `p1`、`t2`：Logistics 物件本來就叫 `p1`、`t2`，會和原名混淆。

| | 一般 | 匿名 |
|---|---|---|
| ＋LLM命名：LLM 命名正確／命名數 | 0/18 | 0/18 |
| ＋兩者：LLM 命名正確／命名數 | 0/18 | 0/18 |
| ＋LLM剔除靜態：剔除 precision／recall | 24.5%／65.4% | 19.6%／94.2% |
| ＋兩者：剔除 precision／recall | 24.5%／65.4% | 19.6%／94.2% |
| 規則1～5＋LLM命名：Strict Top-1/3/5、期望名次 | 1/13/22、5.18 | 1/13/22、5.18 |
| 規則1～5＋LLM剔除靜態：Strict Top-1/3/5、期望名次 | 14/16/17、5.83 | 11/14/15、6.65 |
| 規則1～5＋LLM命名＋剔除：Strict Top-1/3/5、期望名次 | 3/9/17、6.72 | 3/9/15、7.53 |

## 7. LLM 呼叫統計

**一般**（模型 `qwen3.5:27b`）：呼叫 262 次（A 86、B 176），其中 0 次讀自快取；原始呼叫總耗時 4936.0 秒；JSON 解析失敗 0 次。
- A：採用 18、no_predicate 67、驗證失敗 1。失敗原因：predicate 元數 ≠ 1＋狀態參數數 1
- B：630 條靜態條件中剔除 278 條；LLM 沒提到（一律 keep）0 條。

**匿名**（模型 `qwen3.5:27b`）：呼叫 262 次（A 86、B 176），其中 0 次讀自快取；原始呼叫總耗時 5770.3 秒；JSON 解析失敗 1 次。
- A：採用 18、no_predicate 42、驗證失敗 26。失敗原因：predicate 元數 ≠ 1＋狀態參數數 26
- B：630 條靜態條件中剔除 500 條；LLM 沒提到（一律 keep）4 條。回應問題：literal 不在清單內 94；無法解析 JSON 2

## 8. 限制

- 只有 Logistics 30 案（人工注入、每案一條錯誤），30 案只用到 7 組計畫，同組案例的非 LLM Ontology 相同，改善或變差會一起出現。
- 每案只有 4 條計畫；靜態交集會多收條件，LOCM 在動作只出現 1 次時會學壞。
- 規則 5（刪除規則）是看過同一批 30 案的結果後才加入的，沒有用保留集驗證。
- LLM 的領域知識可能來自預訓練（標準 Logistics Domain 很常見），匿名化對照只能部分檢驗這點。
- 只用單一模型（`qwen3.5:27b`）、temperature 0、seed 42；沒有測不同模型或取樣變異。
- 子任務 A 的答案限制在投票表、平手名單與刪去法候選之內，LLM 只能在非 LLM 方法留下的空間中選擇。
- 評估候選對應：純刪除型對應該動作的 add effect 空位，命中代表找到動作與部位，不代表找到缺少的 literal。

## 9. 檢查

**真值只由評估腳本讀取**（掃描本資料夾所有 `.py`）：
- 組出真值檔路徑（開檔）的程式行：`evaluate.py:119: manifest = json.loads((DATA / "evaluation/case_manifest.json").read_text(encoding="utf-8"))`；`evaluate.py:120: _, correct = read_domain_full(DATA / "reference/domain.pddl")`
- 提到 `case_manifest` 或 `reference` 的所有行（含註解、說明文字）：evaluate.py:1、evaluate.py:119、evaluate.py:120、evaluate.py:200、llm_supplement.py:754、make_report.py:27、make_report.py:28、make_report.py:80、make_report.py:262、ontology_build.py:8
- 評估候選與 SBFL `summary.json` 的 `ground_truth_assertion` 一致：30/30。

**基準重現**：`ranking_sbfl`、`ranking_base_r14`、`ranking_base` 與舊 `sbfl_ontology_code` 的 `ranking_sbfl`、`ranking_plan`、`ranking_plan_del` 逐案相同（後者只有規則 5 的標籤文字改名）；主表與 §1.6 相同。

## 10. 檔案與重現

```powershell
python sbfl_ontology_llm/run_all.py                 # 建構＋LLM（沒有快取的才呼叫 Ollama）＋重排＋評估＋報告
python sbfl_ontology_llm/run_all.py --anonymize     # 另跑匿名化版本
python sbfl_ontology_llm/run_all.py --offline       # 只用 llm_cache/ 重現，不呼叫 LLM
```

- `results/Hxx/`：`ontology_{base,llmA,llmB,llmAB}[_anon].json`、`llm_log[_anon].json`、`prompts[_anon]/`、`ranking_{method}.csv`（reasons 欄，LLM 命名來源標【LLM命名】）、`reasoning.json`、`eval.json`。
- `llm_cache/`：每次 LLM 呼叫一個 JSON（prompt 全文、模型、參數、原始回應、解析結果、時間）。
