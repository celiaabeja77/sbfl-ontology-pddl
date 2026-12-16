# 【這支程式在做什麼】用 Ochiai 公式算一行的可疑分數。
#   分數＝ef ÷ √(F × (ef + ep))
#   ef＝有幾個失敗的測試用到這一行
#   ep＝有幾個成功的測試用到這一行
#   F ＝失敗的測試總數（每案都是 2）
# 分數在 0～1 之間，越大越可疑。失敗的測試都用到、成功的測試都沒用到，就是 1。
# 例（F＝2）：
#   ef＝2、ep＝0 → 1.00
#   ef＝2、ep＝1 → 0.82
#   ef＝2、ep＝2 → 0.71
#   ef＝0        → 0
"""The only suspiciousness formula in this baseline."""

import math


# 輸入 ef、ep、F，回傳可疑分數。
def ochiai(ef, ep, total_failure_traces):
    # 檢查：三個數字都必須是 0 以上的整數，而且 ef 不能超過 F
    if any(type(value) is not int or value < 0 for value in (ef, ep, total_failure_traces)):
        raise ValueError("ef, ep and F must be non-negative integer counts.")
    if ef > total_failure_traces:
        raise ValueError("ef cannot exceed F.")
    F = total_failure_traces
    # 先算分母；分母是 0 就不能除，分數直接當成 0
    denominator = math.sqrt(F * (ef + ep))
    if denominator == 0:
        return 0.0
    # 套公式
    score = ef / math.sqrt(F * (ef + ep))
    return score
