# SBFL＋從計畫學到的草稿：找出 PDDL Domain 寫錯的那一行

PDDL Domain 裡有一行寫錯時，計畫會失敗，但很難知道是哪一行。這個研究讓程式把寫錯的那一行排到最前面：

1. **SBFL**：看每一行被成功、失敗的計畫用到幾次，先粗排（Ochiai 分數）。
2. **學草稿**：只看 4 條計畫（2 成功、2 失敗）和題目檔，用 LOCM 學出每個動作前後應該是什麼狀態。不看錯誤 Domain 的前提和效果，也不看正確答案。
3. **檢查**：拿草稿和錯誤 Domain 比對，可疑的行加分。
4. **重新排名**：只重排 SBFL 分數最高的那一群（同分的行）。

錯誤 Domain 的產生方式在另一個 repo：[pddl-domain-fault-injection](https://github.com/celiaabeja77/pddl-domain-fault-injection)。

## 資料夾

每個版本放在自己的資料夾，新版本只借用舊版本的程式，不修改它。

| 資料夾 | 內容 |
|---|---|
| `experiments/logistics_challenge_30_validated/` | Logistics 30 個錯誤 Domain（H08～H55）、計畫、題目。`evaluation/`、`reference/` 是正確答案，只有評估程式會讀 |
| `logistics_assertion_sbfl/` | 第 1 階段 SBFL 的程式和結果 |
| `sbfl_ontology_llm/` | 學草稿（LOCM＋取名字＋固定前提）、規則 1～5；也有讓 LLM 幫忙取名字的試驗，每次呼叫都存在 `llm_cache/` |
| `sbfl_ontology_locm/` | LOCM 規則版：檢查「類別」「唯一狀態」 |
| `sbfl_ontology_hier/` | 階層版：從計畫學出東西的分類和上下層，檢查每一格能放哪幾類 |
| `sbfl_ontology_other_domains/` | 換 domain 測試：blocks、depot、ferry、gripper、miconic 共 86 案 |
| `sbfl_ontology_v3/` | 修好規則 2，新增「拿掉又加回」「動到固定的事」 |
| `sbfl_ontology_v4/` | 種類一樣的格子，改看動作前後的狀態 |
| `sbfl_ontology_v5/` | **目前正式的方法**：「動到固定的事」跳過不帶參數的詞，並關掉「唯一狀態」 |
| `sbfl_ontology_test_fi/` | 規則全部鎖住後，在 fault_injection 的 268 案上測試 |
| `sbfl_ontology_test_neg/` | 用反例（不該成功卻成功的計畫）測 v5，130 案 |
| `sbfl_ontology_locm2_trial/` | 把學草稿的 LOCM 換成 LOCM2（Cresswell & Gregory 2011），再用 v5 排名 |
| `sbfl_ontology_sumo/` | v5 再加上 SUMO（公開的常識知識庫）的檢查。資料夾自己帶齊輸入，可以單獨拿走 |

各資料夾裡的 `README.md` 有更詳細的說明。程式裡標【參考文獻】的是照論文做的，標【自己的設計】的是我們自己定的。

## 主要結果

期望名次＝正解平均排第幾（越小越好）。Strict Top-1/3/5＝同分算最差名次時，正解排進前 1/3/5 名的案數。

| 題目 | 只用 SBFL | v5（目前方法） |
|---|---|---|
| Logistics 30 案 | 11.28；0/0/1 | **1.20；25/29/30** |
| 其他 5 個 domain 86 案 | 9.88 | **7.83** |
| 6 個新 domain 178 案（barman、driverlog、hiking、maze、rovers、tpp） | 11.97；0/23/73 | **10.72；47/63/99** |
| 另外 90 案（miconic、freecell、tidybot） | 15.67 | **14.22；10/17/38** |

- 178 案裡，54 案變好、34 案變差、90 案一樣。maze、hiking、driverlog 進步明顯；rovers、barman、tpp 幾乎沒有進步或變差多於變好。

### 各條檢查準不準（178 案：標對的行數／標出來的行數）

| 檢查 | 標對／標了 |
|---|---:|
| 種類放錯（階層） | 10／10 |
| 位置放錯（狀態） | 4／4 |
| 動到固定的事 | 4／64 |
| 拿掉又加回 | 0／177 |
| 規則 2：換掉 | 31／169 |
| 規則 3：漏寫 | 8／102 |
| 規則 5：多拿掉 | 12／649 |

「拿掉又加回」的 0／177 不能直接解讀成這條規則沒用：出題程式會擋掉「同時新增又刪除同一條」的錯誤，所以 178 案裡本來就沒有這種錯；177 行是 rovers 正確 Domain 本來就有的 6 行，在 30 案裡重複出現。

### 其他試驗（都沒有放進 v5）

| 試驗 | 結果（期望名次） |
|---|---|
| 反例（正式考試 80 案） | SBFL 28.73，v5 28.73，整體沒有幫助 |
| 加上 SUMO（178 案） | v5 10.72 → 10.68，幫助很小 |
| LOCM 換成 LOCM2 | blocks 20 案 5.53 → 6.05，rovers 30 案 21.72 不變 |

## 怎麼跑

**需要：** Python 3.10 或更新的版本、git，不需要 GPU。這裡存的成績都是用 3.10 跑的，建議用同一版。從 3.11 開始，Python 內部排順序的方式不同，學出來的草稿裡參數的先後可能不一樣；但成績不受影響：下面的步驟在 Linux、Python 3.12 全部跑過，報告和 3.10 一樣。如果要從頭學 LOCM2 的草稿（`build_drafts.py`），請用 3.10，因為它要求草稿和存檔完全一樣，順序不同就會停。Mac 沒有測過。程式裡的路徑都從 repo 最上層往下找，下載到哪裡都可以跑。

### 1. 下載和安裝

一行一行執行。第 3 行會把考題下載到 `fault_injection/`，資料夾名稱不能改。

```
git clone https://github.com/celiaabeja77/sbfl-ontology-pddl
cd sbfl-ontology-pddl
git clone https://github.com/celiaabeja77/pddl-domain-fault-injection fault_injection
python -m pip install -r requirements.txt
```

用 Ubuntu 的話，較新的版本沒有 `python` 指令，也不讓人直接裝套件。先在 `sbfl-ontology-pddl` 裡建一個虛擬環境，再執行上面第 4 行：

```
sudo apt install python3-venv
python3 -m venv .venv
source .venv/bin/activate
```

之後每次開新的終端機，都要先執行一次 `source .venv/bin/activate`。

### 2. 先跑 v5（不到 1 分鐘）

Logistics 30 案和其他 5 個 domain 86 案。後一版會讀前一版的結果，所以要照順序跑。

```
python sbfl_ontology_v3/run.py
python sbfl_ontology_v4/run.py
python sbfl_ontology_v5/run.py
```

看 `sbfl_ontology_v5/results/report.md`：v5 那一欄，Logistics 應該是 **1.20**，其他 5 個合計是 **7.83**。

### 3. 再跑公平測試 268 案（約 10 分鐘）

```
python sbfl_ontology_test_fi/run.py
```

看 `sbfl_ontology_test_fi/results/report.md`：「真正的考試」178 案，SBFL-only 應該是 **11.97**，「v5（關掉唯一狀態）」是 **10.72**。

### 4. 其他試驗（想看再跑）

| 指令 | 時間 | 結果在哪 |
|---|---|---|
| `python sbfl_ontology_test_neg/run.py` | 約 6 分鐘 | `sbfl_ontology_test_neg/results/report.md` |
| `python sbfl_ontology_sumo/rank_sumo.py`，再跑 `python sbfl_ontology_sumo/evaluate_sumo.py` | 不到 1 分鐘 | `sbfl_ontology_sumo/results/report.md` |
| `python sbfl_ontology_locm2_trial/rank_locm2.py`，再跑 `python sbfl_ontology_locm2_trial/evaluate_rank.py` | 不到 1 分鐘 | `sbfl_ontology_locm2_trial/results/rank_report.md` |

- 只想看成績不用跑，每個資料夾的 `results/` 已經放了跑好的結果。
- LOCM2 那一列用的是存好的草稿。要從頭學草稿，先跑 `build_drafts.py`，會慢很多。
- 重跑後 `git status` 可能會列出很多檔案，大多只是換行字元不同。

2026-12-30 從 GitHub 重新下載、全新安裝，照上面的步驟跑過，報告都和這裡存的一樣：

- Windows、Python 3.10，以及 Linux（Ubuntu 24.04）、Python 3.12：全部的指令。
- Windows、Python 3.13 和 3.14：只跑 v3～v5、SUMO、LOCM2 排名。

需要 LLM 的部分（`sbfl_ontology_llm/` 的取名字、`sbfl_ontology_sumo/` 的 LLM 對詞）要有 Ollama 和 qwen3.5:27b，上面的步驟都用不到。

## 要注意的地方

- **Logistics 30 案和其他 86 案是看過結果後才改規則的**，成績會偏好。178 案在測試時是第一次看，比較公平；但現在也看過了，之後要用沒看過的題目再測。
- 錯誤都是程式自動改一行產生的，不是真人寫錯的。上面的主要結果都是「正例」（正確的計畫在錯誤 Domain 上會失敗）；「反例」另外測，見 `sbfl_ontology_test_neg/`，其中 childsnack 15 案跑不起來。
- LOCM 的結果和 Python 的雜湊種子有關，所有程式都固定 `PYTHONHASHSEED=0`。
- LOCM 用 macq 0.4.1，並修了 3 個錯誤，說明在 `sbfl_ontology_llm/locm_patched.py` 開頭。
- 沒有放上來的檔案：`sbfl_ontology_test_fi` 和 `sbfl_ontology_test_neg` 裡 tidybot 的 `ontology_base.json`（每份約 11 MB），跑各自的 `run.py` 就會重新產生。
