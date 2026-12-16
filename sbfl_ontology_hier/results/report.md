# 兩個改動的結果

改動一：類別上下層（階層）＋規則「階層」。改動二：刪掉草稿裡「拿掉又加回」的條件。
兩個改動都在對答案之前定好，對答案之後沒有再改。

## 主表（30 案）

| 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 期望名次 | 最前群組大小 | 正解在最前群組 |
|---|---|---|---:|---:|---:|
| SBFL-only | 0/0/1 | 30/30/30 | 11.28 | 21.57 | 30 |
| 規則 1～5 | 13/21/22 | 25/28/29 | 4.30 | 2.97 | 25 |
| 現在最好的（規則 1～5＋LOCM 規則） | 16/24/25 | 25/28/29 | 3.45 | 1.93 | 25 |
| 現在最好的＋改動二（刪拿掉又加回） | 17/24/25 | 25/28/30 | 3.40 | 1.83 | 25 |
| 現在最好的＋改動一（階層） | 16/24/25 | 25/28/29 | 3.45 | 1.93 | 25 |
| 現在最好的＋兩個改動 | 17/24/25 | 25/28/30 | 3.40 | 1.83 | 25 |

## 和「現在最好的」逐案比

| 方法 | 變好 | 變差 |
|---|---|---|
| 現在最好的＋改動二（刪拿掉又加回） | 2 案（H41、H54） | 0 案（無） |
| 現在最好的＋改動一（階層） | 0 案（無） | 0 案（無） |
| 現在最好的＋兩個改動 | 2 案（H41、H54） | 0 案（無） |

## 依錯誤類型（Strict Top-1/3/5，逗號後是期望名次）

| 錯誤類型（案數） | 現在最好的（規則 1～5＋LOCM 規則） | 現在最好的＋兩個改動 |
|---|---|---|
| 新增（14） | 6/12/12，4.39 | 6/12/12，4.32 |
| 刪除（3） | 3/3/3，1.00 | 3/3/3，1.00 |
| 替換（13） | 7/9/10，3.00 | 8/9/10，2.96 |

## 改動二刪了什麼

30 案中有 4 案刪了條件，共刪 16 對「拿掉又加回」。

- H41：drive-truck (location ?loc-from)、drive-truck (location ?loc-to)、fly-airplane (location ?loc-from)、load-airplane (location ?loc)
- H43：drive-truck (location ?loc-from)、drive-truck (location ?loc-to)、fly-airplane (location ?loc-from)、load-airplane (location ?loc)
- H51：drive-truck (location ?loc-from)、drive-truck (location ?loc-to)、fly-airplane (location ?loc-from)、load-airplane (location ?loc)
- H54：drive-truck (location ?loc-from)、drive-truck (location ?loc-to)、fly-airplane (location ?loc-from)、load-airplane (location ?loc)

## 規則「階層」標得準不準

標了 5 案、5 行，其中 5 行是正解。
LOCM 規則沒標到、只有「階層」標到的：0 行，其中 0 行是正解。

| 案例 | 正解 | 「階層」標到的行 | 理由 | 現在最好的名次 | 兩個改動後的名次 |
|---|---|---|---|---|---|
| H26 | LOAD-TRUCK.effect[2] | LOAD-TRUCK.effect[2] | in 的第 1 格只能放 第1類(?obj)，這裡放了 第4類(?truck) | 2～3 | 2～3 |
| H28 | UNLOAD-TRUCK.precondition[5] | UNLOAD-TRUCK.precondition[5] | in 的第 1 格只能放 第1類(?obj)，這裡放了 第4類(?truck) | 1～1 | 1～1 |
| H44 | LOAD-TRUCK.effect[2] | LOAD-TRUCK.effect[2] | at 的第 2 格只能放 第3類(?loc/?loc-from/?loc-to)，這裡放了 第4類(?truck) | 1～1 | 1～1 |
| H45 | UNLOAD-TRUCK.effect[2] | UNLOAD-TRUCK.effect[2] | in 的第 2 格只能放 第2類(?airplane)、第4類(?truck)，這裡放了 第3類(?loc/?loc-from/?loc-to) | 1～1 | 1～1 |
| H46 | DRIVE-TRUCK.effect[2] | DRIVE-TRUCK.effect[2] | in 的第 1 格只能放 第1類(?obj)，這裡放了 第4類(?truck) | 1～1 | 1～1 |

## 學到的階層（H51）

- 第1類(?obj)、第2類(?airplane)、第3類(?loc/?loc-from/?loc-to)、第4類(?truck)、第5類(?city)　共同的勾：（沒有共同的勾）　（最上層）
- 第1類(?obj)、第2類(?airplane)、第4類(?truck)　共同的勾：at 第1格　；上一層：第1類(?obj)、第2類(?airplane)、第3類(?loc/?loc-from/?loc-to)、第4類(?truck)、第5類(?city)
- 第2類(?airplane)、第4類(?truck)　共同的勾：at 第1格、in 第2格　；上一層：第1類(?obj)、第2類(?airplane)、第4類(?truck)
- 第1類(?obj)　共同的勾：at 第1格、in 第1格、obj 第1格　；上一層：第1類(?obj)、第2類(?airplane)、第4類(?truck)
- 第2類(?airplane)　共同的勾：airplane 第1格、at 第1格、in 第2格　；上一層：第2類(?airplane)、第4類(?truck)
- 第3類(?loc/?loc-from/?loc-to)　共同的勾：airport 第1格、at 第2格、in-city 第1格、location 第1格　；上一層：第1類(?obj)、第2類(?airplane)、第3類(?loc/?loc-from/?loc-to)、第4類(?truck)、第5類(?city)
- 第4類(?truck)　共同的勾：at 第1格、in 第2格、truck 第1格　；上一層：第2類(?airplane)、第4類(?truck)
- 第5類(?city)　共同的勾：city 第1格、in-city 第2格　；上一層：第1類(?obj)、第2類(?airplane)、第3類(?loc/?loc-from/?loc-to)、第4類(?truck)、第5類(?city)
- 「是一種」：第3類(?loc/?loc-from/?loc-to) 裡有 12/25 個是 airport → airport 是一種 第3類(?loc/?loc-from/?loc-to)
