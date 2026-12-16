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
| `sbfl_ontology_v6/` | 試驗：取不到名字的詞當成「不知道」。沒有採用（見下面） |
| `sbfl_ontology_test_fi/` | 規則全部鎖住後，在 fault_injection 的 268 案上測試 |
| `sbfl_ontology_locm2_trial/` | LOCM2 小試（Cresswell & Gregory 2011）。**還沒做完**：程式和論文例子的測試完成，blocks 的草稿建好了，rovers 還沒跑、也還沒對答案 |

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
- **v6** 在 178 案從 10.72 進步到 10.46，但 Logistics 從 1.20 變成 2.20、86 案從 7.83 變成 8.38，所以沒有採用。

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

## 怎麼重跑

程式裡的路徑都是從 repo 的最上層資料夾往下找，下載到哪裡都可以跑。

1. 需要 Python 3.10 和 macq 0.4.1（`pip install macq==0.4.1`）。
2. 268 案的評分要用錯誤注入的答案，請先把另一個 repo 下載到 `fault_injection/`：
   ```
   git clone https://github.com/celiaabeja77/pddl-domain-fault-injection fault_injection
   ```
3. 在 repo 最上層，照這個順序跑：
   ```
   python sbfl_ontology_v3/run.py
   python sbfl_ontology_v4/run.py
   python sbfl_ontology_v5/run.py
   python sbfl_ontology_test_fi/run.py
   python sbfl_ontology_v6/rank_v6.py
   python sbfl_ontology_locm2_trial/test_locm2.py
   ```
   v6 要放在 268 案之後，因為它要用 268 案產生的 tidybot 草稿。

在 Windows、Python 3.10.11 上從乾淨的複本照上面的步驟跑過一次（2026-12-16）：排名、成績和報告都和這裡存的一模一樣；重新產生的 30 份 tidybot 草稿也和原本的一樣。`sbfl_ontology_test_fi/run.py` 會重新抄一次考題到 `data/`，git 可能會說這些檔案改了，其實只是換行字元不同，內容一樣。

`sbfl_ontology_llm/` 裡呼叫 LLM 的部分是在學校主機（Python 3.12）跑的，這份說明不包含它。

## 要注意的地方

- **Logistics 30 案和其他 86 案是看過結果後才改規則的**，成績會偏好。178 案在測試時是第一次看，比較公平；但現在也看過了，之後要用沒看過的題目再測。
- 錯誤都是程式自動改一行產生的，不是真人寫錯的。目前的成績只有「正例」（正確的計畫在錯誤 Domain 上會失敗），「反例」還沒用這套方法測。
- LOCM 的結果和 Python 的雜湊種子有關，所有程式都固定 `PYTHONHASHSEED=0`。
- LOCM 用 macq 0.4.1，並修了 3 個錯誤，說明在 `sbfl_ontology_llm/locm_patched.py` 開頭。
- 沒有放上來的檔案：`sbfl_ontology_test_fi/results/tidybot/*/ontology_base.json`（每份約 11 MB），可以用 `sbfl_ontology_test_fi/rank_fi.py` 重新產生。
