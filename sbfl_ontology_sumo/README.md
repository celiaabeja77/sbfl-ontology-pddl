# SBFL＋草稿＋SUMO：可帶走的資料夾

在 v5（關掉唯一狀態）上，再加上 SUMO 的檢查。
這個資料夾需要的東西都在裡面，不讀外面的資料夾，可以整包拿去學校主機跑。

## 在學校主機怎麼跑
```
conda activate pddl
cd sbfl_ontology_sumo
bash run_all.sh
```
Ollama 不在本機時：`OLLAMA_URL=http://主機:11434 bash run_all.sh`
跑完把 `llm/llm_cache/` 和 `results/` 帶回來。

`run_all.sh` 做三件事：
1. `python llm/run_llm.py`：10 題（每個 domain 1 題）問 qwen3.5:27b，回答存在 `llm/llm_cache/`
2. `python rank_sumo.py --llm`：A、A2、C 三種做法都排名，不讀答案，排完存指紋 `results/frozen_llm.json`
3. `python evaluate_sumo.py`：檢查指紋後才對答案，寫到 `results/report.md`

只需要 Python 3（標準函式庫，不用另外安裝套件）。

## SUMO 是什麼
公開的大型通用本體（https://www.ontologyportal.org/），Niles & Pease (2001)。
檔案在 `sumo_files/`，從 GitHub `ontologyportal/sumo` 下載（commit 記在 `commit.txt`，指紋在 `sha256.txt`）。授權：GPL／IEEE。

## 三種把詞對到 SUMO 的做法
| 代號 | 做法 |
|---|---|
| `sumo_official`（A） | SUMO 官方的 WordNet 對照表＋小對照表（at＝located、in＝在裡面）。跑之前定好。 |
| `sumo_official_typed`（A2） | 同 A，但 Domain 有寫型別時只看型別。**看到 A 在 rovers 標了 118 行（還沒對答案）後才改的。** |
| `sumo_llm`（C） | 讓 LLM（qwen3.5:27b）對。題目在 `llm/jobs/`。 |

LLM 和程式都只看得到名稱（:types、:predicates、動作名稱和參數），看不到前提、效果和答案。

## SUMO 的檢查（規則來自 SUMO，套用方式是自己設計的）
| 檢查 | SUMO 的規則 | 放在 |
|---|---|---|
| 種類 | located 的第 2 格是地方；地方不會裝著東西 | 第一順位 |
| 移動 | Translocation：被移動的東西，開始時在起點，結束時在終點 | 第二順位 |
| 放到 | Putting：放到某處之後，在那裡 | 第二順位 |
| 拿走 | Removing：拿走之前在那裡，之後不在 | 第二順位 |

起點和終點看草稿（LOCM）。細節寫在 `sumo_check.py`。

## 資料夾內容
| 位置 | 內容 |
|---|---|
| `data/<domain>/<案例>/` | 10 個 domain、298 題的輸入：錯誤 Domain、草稿、v5 的排名 |
| `answers/` | 正確答案，只有 `evaluate_sumo.py` 會讀 |
| `lib/` | 從原本的程式複製的兩個工具：`pddl_io.py`（讀 PDDL）、`rank_lines.py`（只有排名函式 `rank()`） |
| `llm/jobs/` | 要問 LLM 的 10 題 |
| `sumo_files/` | SUMO 檔案 |

草稿 `ontology_base.json` 刪掉了每個動作的 `static_refuted`（用不到，tidybot 的檔案太大），其他和原檔一樣。

## 已知的結果（做法 A、A2，2026-12-16 在自己的電腦跑）
| 題目 | v5 | A | A2 |
|---|---:|---:|---:|
| Logistics 30 題 | 1.20 | 1.20 | 1.20 |
| 公平的 178 題 | 10.72 | 10.69 | 10.68 |
| 另外的 90 題 | 14.22 | 14.22 | 14.22 |

在學校主機跑，A、A2 的數字應該一模一樣；不一樣就是有東西沒帶齊。

## 事後修正（2026-12-17，看到 LLM 回答後才改，答案還沒看）
第一次跑 C 時一行都沒標。原因是程式讀不懂 LLM 的寫法，不是 LLM 判斷不出來。改了兩個地方，LLM 沒有重問：
1. `llm_map.py`：LLM 把整行抄來當名字（`load-truck(?obj ?truck ?loc)`、`?h - hand`、`(at ?obj ?loc)`），現在只取名字本身。
2. `sumo_check.py`：LLM 把兩個 predicate 都說成「在某處」時（例如 at 和 in-city），看參數挑一個：先比型別，再看草稿裡那類東西的狀態叫什麼；挑不出剛好一個就不檢查。
A、A2 的排名確認和改之前一模一樣。第一次的結果請另存成 `results_llm_讀錯版/`。

`check_llm.py`：印出每個 domain 的 LLM 回答、有沒有解析成功、程式讀成什麼（不讀答案）。

## 注意
- Logistics 30 題和 fault_injection 的 268 題，之前都看過結果，所以這不是完全公平的考試。
- 對照組是 v5，排名直接讀 v5 存好的分數；程式會先確認不加 SUMO 時排出來和 v5 一模一樣，不一樣就停止。
