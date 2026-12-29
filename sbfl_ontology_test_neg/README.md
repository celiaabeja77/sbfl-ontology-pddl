# 用 130 題反例考（新規則已拿掉）

計畫和所有決定寫在 `../反例_要改什麼.md`（第 3～6 節）。

**考題：** `fault_injection/output_negative_with_S/`，130 題、10 個 domain，只讀不寫。
- 每題有 N1、N2 兩條反例：在錯誤 Domain 上跑得完，在正確 Domain 上跑不完。
- 每題補了 S1、S2 兩條成功計畫。
- 錯誤種類：刪前提、多加新增效果、刪刪除效果。

**和公平測試（`sbfl_ontology_test_fi`）不一樣的地方**
- **SBFL 用 S1、S2、N1、N2。** 「失敗」的意思是實際結果和該有的結果不同，所以 N 在錯誤 Domain 上跑得完就算失敗。
- **名單每個動作有三種空位：** 新增效果空位，加上新的前提空位、刪除效果空位。
- **新的兩種空位不交給任何檢查，只用 SBFL 排。** 兩條新規則在正例上誤報太多，已經拿掉，見 `results_false_alarm/`。
- **草稿只用成功計畫學，分兩組並排報告：**
  - `s2`：用 S1、S2 學。
  - `s4`：用 S1～S4 學。S3、S4 是照同一個固定順序接著取的。
- **檢查和排名方法照搬** `sbfl_ontology_test_fi/methods.py`，一條都不改。

**執行**

先照最上層 README 把 fault_injection 下載到 repo 最上層。放在別的地方時，要先設定它的位置：
```powershell
$env:FAULT_INJECTION_DIR = "你的路徑\fault_injection"
```
```powershell
python sbfl_ontology_test_neg\run.py
```
結果在 `results\report.md`。

| 程式 | 做什麼 |
|---|---|
| `neg_paths.py` | 共用的路徑和設定 |
| `prepare.py` | 抄考題，不抄答案；S3、S4 照固定順序接著取 |
| `check_sbfl_same.py` | 確認照搬的 SBFL 在 268 題正例上和公平測試一模一樣 |
| `rank_neg.py` | SBFL、建草稿、檢查、排名（不讀答案） |
| `evaluate_neg.py` | 對答案、寫報告（只有這支讀答案） |
| `slot_rules.py` | 兩條新規則（少了前提、少了刪除）。**沒有用在排名裡**，只給誤報檢查用 |
| `false_alarm_check.py` | 新規則的誤報檢查，只用正例 |

**已知問題：** childsnack 15 題跑不起來。它的 Domain 有常數 `kitchen`，借來的模擬器（`sbfl_ontology_other_domains/tools.py` 的 `replay`）不認得常數，第一步 SBFL 就停了。報告裡照實列出。
