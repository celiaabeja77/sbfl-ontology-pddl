# 現在最好的方法＋兩個改動

現在最好的方法＝SBFL＋規則 1～5＋LOCM 規則（`sbfl_ontology_locm/`）。這裡只加兩個改動，其他都沒動。
原本的資料夾都沒有修改，這裡只讀取它們的程式和結果。

| 改動 | 做什麼 | 程式 |
|---|---|---|
| 一：階層 | 替物件類別建上下層（照 Cimiano 等人 2005 的 FCA 方法），再加規則「階層」：每個詞的每一格只能放某一群東西 | `hierarchy.py` |
| 二：刪拿掉又加回 | 同一個動作裡「拿掉」和「加上」一模一樣的條件，兩條一起刪掉 | `clean_draft.py` |

兩個改動都在對答案之前定好，對答案之後沒有再改。

## 執行

```
python sbfl_ontology_hier/run.py
```

結果在 `results/report.md`。每案的 `hierarchy.json` 是學到的階層，`cleaned.json` 是刪掉的條件，
`violations.json` 是被標為可疑的行和理由。

## 程式

| 程式 | 做什麼 |
|---|---|
| `run.py` | 總開關：先排名，排完才對答案 |
| `rank_hier.py` | 排名（不讀正確答案） |
| `evaluate_hier.py` | 對答案、寫報告（只有這支讀正確答案） |
| `hierarchy.py` | 改動一 |
| `clean_draft.py` | 改動二 |
| `hier_paths.py` | 共用的路徑和讀檔工具 |
