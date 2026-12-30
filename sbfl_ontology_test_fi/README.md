# 用 fault_injection 的 268 案考所有版本

考題：`fault_injection/output/`（主要組正例，9 個 domain，268 案）。這裡只讀不寫。
規則在考試前鎖住，全部照搬（`check_same.py` 確認在舊的 86 案上，8 種方法的名次一模一樣）。

- 真正的考試：barman、driverlog、hiking、maze、rovers、tpp（178 案）
- 分開算：miconic（之前看過結果）、freecell、tidybot（在 Lin 2025 測試集裡）

「前提是否定」的行不套規則，只用 SBFL 排（為了跑得起來，不是改規則）。

執行（在 repo 最上層）：`python sbfl_ontology_test_fi/run.py`，結果在 `results\report.md`。

| 程式 | 做什麼 |
|---|---|
| `prepare.py` | 抄考題（不抄答案） |
| `check_same.py` | 確認照搬的排法和之前一樣 |
| `methods.py` | 8 種方法的排法 |
| `rank_fi.py` | SBFL、建草稿、檢查、排名（不讀答案） |
| `evaluate_fi.py` | 對答案、寫報告（只有這支讀答案） |
| `save_hierarchy.py` | 把每案的類別上下層存成 `hierarchy.json`（只給人看，不動排名） |
