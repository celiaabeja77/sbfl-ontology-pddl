# SBFL＋規則 1～5＋LOCM 規則：結果

兩條規則來自 LOCM 的假設，對答案之前就定好。但決定用這兩條時，已經看過這 30 案，所以還要換 domain 驗證。

## 主表（30 案）

| 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 期望名次 | 最前群組大小 | 正解在最前群組 |
|---|---|---|---:|---:|---:|
| SBFL-only | 0/0/1 | 30/30/30 | 11.28 | 21.57 | 30 |
| 規則 1～5（原本最好的） | 13/21/22 | 25/28/29 | 4.30 | 2.97 | 25 |
| LOCM 規則 | 1/12/13 | 30/30/30 | 7.15 | 13.30 | 30 |
| LOCM 規則＋規則 1～5 | 16/24/25 | 25/28/29 | 3.45 | 1.93 | 25 |
| LOCM 規則＋規則 1～5（不用 SBFL） | 11/15/19 | 17/18/26 | 7.73 | 3.37 | 17 |

LOCM 規則＋規則 1～5 和規則 1～5 逐案比：4 案變好（H26、H28、H51、H52）、0 案變差（無）。

## 依錯誤類型

格子內是 Strict Top-1/3/5，逗號後是期望名次。

| 錯誤類型（案數） | SBFL-only | 規則 1～5（原本最好的） | LOCM 規則 | LOCM 規則＋規則 1～5 |
|---|---|---|---|---|
| 新增（14） | 0/0/0，13.57 | 4/11/11，4.71 | 0/3/3，10.57 | 6/12/12，4.39 |
| 刪除（3） | 0/0/0，10.67 | 3/3/3，1.00 | 0/3/3，1.50 | 3/3/3，1.00 |
| 替換（13） | 0/0/1，8.96 | 6/7/8，4.62 | 1/6/7，4.77 | 7/9/10，3.00 |

## LOCM 規則標得準不準

30 案中有 12 案標出可疑的行，其中 12 案標到正解。

| 規則 | 標了幾案 | 標了幾行 | 標對幾行 |
|---|---:|---:|---:|
| 類別 | 5 | 5 | 5 |
| 唯一狀態 | 11 | 23 | 7 |

## 逐案（有標出可疑行的）

| 案例 | 類型 | 正解 | LOCM 規則標到的行 | 規則 1～5 名次 | 加 LOCM 規則的名次 |
|---|---|---|---|---|---|
| H21 | 刪除 | LOAD-TRUCK.add_effect_slot | LOAD-TRUCK.effect[1]（唯一狀態）、LOAD-TRUCK.add_effect_slot（唯一狀態） | 1～1 | 1～1 |
| H23 | 刪除 | DRIVE-TRUCK.add_effect_slot | DRIVE-TRUCK.effect[1]（唯一狀態）、DRIVE-TRUCK.add_effect_slot（唯一狀態） | 1～1 | 1～1 |
| H25 | 刪除 | UNLOAD-TRUCK.add_effect_slot | UNLOAD-TRUCK.effect[1]（唯一狀態）、UNLOAD-TRUCK.add_effect_slot（唯一狀態） | 1～1 | 1～1 |
| H26 | 替換 | LOAD-TRUCK.effect[2] | LOAD-TRUCK.effect[1]（唯一狀態）、LOAD-TRUCK.effect[2]（類別）、LOAD-TRUCK.add_effect_slot（唯一狀態） | 2～23 | 2～3 |
| H28 | 替換 | UNLOAD-TRUCK.precondition[5] | UNLOAD-TRUCK.precondition[5]（類別） | 1～23 | 1～1 |
| H29 | 替換 | LOAD-TRUCK.effect[1] | LOAD-TRUCK.effect[1]（唯一狀態）、LOAD-TRUCK.effect[2]（唯一狀態）、LOAD-TRUCK.add_effect_slot（唯一狀態） | 1～1 | 1～1 |
| H44 | 替換 | LOAD-TRUCK.effect[2] | LOAD-TRUCK.effect[1]（唯一狀態）、LOAD-TRUCK.effect[2]（類別）、LOAD-TRUCK.add_effect_slot（唯一狀態） | 1～1 | 1～1 |
| H45 | 替換 | UNLOAD-TRUCK.effect[2] | UNLOAD-TRUCK.effect[1]（唯一狀態）、UNLOAD-TRUCK.effect[2]（類別）、UNLOAD-TRUCK.add_effect_slot（唯一狀態） | 1～1 | 1～1 |
| H46 | 替換 | DRIVE-TRUCK.effect[2] | DRIVE-TRUCK.effect[1]（唯一狀態）、DRIVE-TRUCK.effect[2]（類別）、DRIVE-TRUCK.add_effect_slot（唯一狀態） | 1～1 | 1～1 |
| H50 | 新增 | LOAD-TRUCK.effect[3] | LOAD-TRUCK.effect[3]（唯一狀態）、LOAD-TRUCK.add_effect_slot（唯一狀態） | 1～1 | 1～1 |
| H51 | 新增 | UNLOAD-TRUCK.effect[3] | UNLOAD-TRUCK.effect[3]（唯一狀態）、UNLOAD-TRUCK.add_effect_slot（唯一狀態） | 1～8 | 1～1 |
| H52 | 新增 | UNLOAD-AIRPLANE.effect[3] | UNLOAD-AIRPLANE.effect[3]（唯一狀態）、UNLOAD-AIRPLANE.add_effect_slot（唯一狀態） | 1～3 | 1～1 |
