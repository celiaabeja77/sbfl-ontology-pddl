# v5：關掉「唯一狀態」、修好「動到固定的事」

在 v4（`sbfl_ontology_v4`）上改兩個地方，其他都沒動。v4、v3 和其他資料夾都只讀不寫。

- 改一：關掉「唯一狀態」
- 改二：「動到固定的事」遇到後面不帶東西的詞（`handempty`、`empty-ferry`）就跳過，
  因為 LOCM 只追蹤東西，學不到這種詞（`fixed_static.py`）

兩個改動分開排一次、合起來排一次，結果在 `results\report.md`。

執行（在 repo 最上層）：`python sbfl_ontology_v5/run.py`

這兩個改動是看過其他 5 個 domain 的結果才決定的，所以那 86 案已經不是公平的測試。
