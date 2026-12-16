# 換其他 domain 測試

看 SBFL＋規則 1～5＋LOCM 規則在別的 domain 有沒有用。**方法的程式直接用原本的，一行都不改。**

## 跑之前就定好的事

1. 測 5 個 domain：
   - 物件一次大多只有一種狀態（和 Logistics 像）：Gripper、Ferry、Miconic
   - 物件同時有好幾種狀態：Blocksworld、Depot
2. 每個 domain 用程式隨機產生 60 題，用 Fast Downward 在正確 Domain 上求出計畫。
3. 每個 domain 最多 20 個錯誤 Domain，每個只改一行：新增 9、刪除 2、替換 9（比例和 Logistics 的 14/3/13 相近）。
   改哪一行由程式隨機決定，種子固定。刪除只刪新增效果（和 Logistics 一樣，正解是空位）。
4. 每案取 2 條成功、2 條失敗的計畫，照題號順序取最前面的。湊不到的錯誤就換下一個。
5. 排名全部存好才對答案。看到結果之後不改方法、不換案例，好壞都報告。

預期：和 Logistics 像的 domain 有幫助；Blocksworld、Depot 可能沒幫助，甚至誤標。

## 執行

```
python sbfl_ontology_other_domains/run.py
```

結果在 `results/report.md`。
