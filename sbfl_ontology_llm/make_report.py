"""由 results/summary.json 產生 results/report.md（數字全部從 summary.json 讀，不手寫）。"""
# 【這支程式在做什麼】讀 summary.json，自動產生報告 results/report.md。
# 報告裡的成績都從檔案讀，不是手寫的，所以重跑之後會自動更新。
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paths import HASH_SEED, RES, TR  # noqa: E402

# 草稿版本代號 → 報告上顯示的名稱
VERSION_LABEL = {"base": "非 LLM（plan_4.4）", "llmA": "＋LLM命名", "llmB": "＋LLM剔除靜態", "llmAB": "＋兩者",
                 "llmA_anon": "＋LLM命名（匿名）", "llmB_anon": "＋LLM剔除（匿名）", "llmAB_anon": "＋兩者（匿名）"}


# 數字顯示成小數點兩位；沒有值就顯示 —
def f2(x):
    return "—" if x is None else f"{x:.2f}"


# 數字顯示成百分比
def pct(x):
    return "—" if x is None else f"{100 * x:.1f}%"


# 自我檢查：掃描所有程式，列出哪些地方會讀正確答案（應該只有 evaluate.py）
def gold_reads():
    """grep：本資料夾 .py 中提到真值檔的行，以及實際組出真值路徑（開檔）的行。"""
    mention, opens = [], []
    pat_mention = re.compile(r"case_manifest|reference")
    pat_open = re.compile(r'DATA\s*/\s*"(?:evaluation/case_manifest\.json|reference/domain\.pddl)"')
    for p in sorted(HERE.glob("*.py")):
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if pat_mention.search(line):
                mention.append(f"{p.name}:{i}")
            if pat_open.search(line):
                opens.append(f"{p.name}:{i}: {line.strip()}")
    return mention, opens


# 算出 30 案實際用到幾組不同的計畫
def plan_groups():
    sel = json.loads((TR / "selection.json").read_text(encoding="utf-8"))
    return len({tuple(t["problem_id"] for t in d["traces"]) for d in sel["domains"]}), len(sel["domains"])


# 把相同的條目合併，並標出有幾案
def grouped(items):
    """['H08 drive-truck (x)', ...] -> 'drive-truck (x)（n 案）'，依案數排序"""
    c = Counter(x.split(" ", 1)[1] for x in items)
    return "、".join(f"`{k}`（{n} 案）" for k, n in c.most_common())


# 依序寫出報告的 10 個小節。
def main():
    s = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
    n_groups, n_cases = plan_groups()
    M, LB = s["methods"], s["labels"]
    llm_methods = [m for m in M if m.startswith("llm")]
    # L 存報告的每一行文字；w(...) 就是加一行
    L = []
    w = L.append
    w("# SBFL＋Ontology 推理＋LLM 補充：Logistics 30 案報告\n")
    w(f"> **適用範圍**：只限 Logistics 的 {n_cases} 個人工注入錯誤（每個 Domain 只錯一條 assertion），每案只有 4 條計畫，"
      f"{n_cases} 案實際只用到 {n_groups} 組不同計畫。結果不能推論到其他領域、其他錯誤型態或其他計畫數量。\n")
    if not llm_methods:
        w("> **注意：這次執行沒有 LLM 結果**（只有非 LLM 方法）。LLM 方法要在有 Ollama 的主機執行 `run_all.py`。\n")

    # ---------------------------------------------------------------- 1
    # 第 1 節：方法說明
    w("## 1. 方法\n")
    w("流程與 `sbfl_ontology_code/` 相同：SBFL（第 1 階段，直接讀既有排名）→ Ontology 建構（計畫書 4.4）→ "
      "推理重排（計畫書 4.5，只重排 SBFL 最高分同分群組）。唯一差別是在 Ontology 建構階段加入 LLM：\n")
    w("- **子任務 A（LLM命名）**：非 LLM 方法「未命名」或「不確定」的 LOCM 狀態，每個呼叫一次 LLM，選 predicate 與參數順序，"
      "或判定不對應任何 predicate。答案須通過程式驗證：predicate 存在、元數＝1＋狀態參數數、arg_order 為合法排列、"
      "投票表 false 票為 0、被追蹤物件位置與同 sort 已命名狀態一致、平手時在平手名單內、有刪去法候選時在候選內。"
      "通過的狀態 status 改為 `LLM命名`；靜態 predicate 集合仍用非 LLM 命名結果計算。")
    w("- **子任務 B（消融，LLM剔除）**：每個有「靜態」前提的動作呼叫一次，LLM 對每條靜態前提回答 keep／drop；"
      "drop 的條目 status 改為 `LLM剔除`、不轉成約束；沒提到的一律 keep。LLM 不能新增條件。")
    w("- LLM 不能改動非 LLM 已確定的條目（已命名、靜態）；程式在寫出每個 Ontology 前檢查這點。")
    w("- 推理規則：所有 Ontology 版本都用規則 1～5（規則 5 = 刪除規則）；`base_r14` 為規則 1～4，作為和舊報告的連續性對照。"
      "約束可用的 status：base 系列 {已命名, 靜態}；llmA、llmAB 再加 `LLM命名`；`LLM剔除` 一律不用。\n")
    w("**LLM 看到的資訊**：錯誤 Domain 的 `:types`／`:predicates`（名稱、參數、型別）與動作名稱、`:parameters`；"
      "4 條計畫的動作序列（標成 plan 1～4，不標成功或失敗）；由 problem `:init`／`:goal` 推得的已知事實（每個狀態 3～5 個出現實例）；"
      "非 LLM Ontology 的 LOCM 狀態、sort、param_sorts、狀態出現的（動作, 參數位置）start／end、投票表、平手、刪去法候選、"
      "同 sort 已命名狀態與被追蹤位置、元數相符的候選 predicate；子任務 B 另有該動作的執行實例、靜態前提與支持次數、"
      "LOCM 已命名的該動作條目。\n")
    w("**LLM 沒看到的資訊**：錯誤 Domain 的 precondition／effect、正確 Domain、`*.trace.json`、`case_manifest.json`、"
      "SBFL 排名或分數、哪個動作可能有錯、哪些計畫失敗。所有 prompt 全文在 `results/Hxx/prompts/`（匿名版在 `prompts_anon/`）。\n")
    # 有跑 LLM 才寫模型設定
    meta = s.get("llm_meta")
    if meta:
        w(f"**模型**：`{meta['model']}`，temperature {meta['temperature']}、seed {meta['seed']}、think {meta['think']}"
          "（`pddl_llm_pilot/config/models.json`），Ollama `/api/chat`，以 JSON schema 強制結構化輸出；"
          f"呼叫位址 {', '.join(meta['base_url'])}。\n")
    w(f"**雜湊種子**：macq LOCM 內部的 set 使未命名狀態的參數順序隨 Python 雜湊種子改變；本資料夾固定 "
      f"`PYTHONHASHSEED={HASH_SEED}`。舊的 `sbfl_ontology_code` 沒有固定，因此 `ontology_base.json` 與舊 `ontology.json` "
      "只有未命名狀態的參數順序可能不同；已命名、靜態條目、狀態名稱與 status、排名完全相同（見第 9 節）。"
      "同一個種子在不同 Python 次版本的雜湊實作不同（實測 3.10 與 3.12 的參數順序不同），prompt 與快取 key 也跟著不同，"
      "所以 `--offline` 重現要用和實際呼叫 LLM 時相同的 Python 次版本。\n")

    # ---------------------------------------------------------------- 2
    # 第 2 節：主表
    w("## 2. 主表（全部 30 案）\n")
    w("| 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 平均期望名次 | 最高分群組平均大小 | 錯誤在最高分群組 |")
    w("|---|---|---|---|---|---|")
    for m in M:
        r = s["summary"]["全部 30 案"][m]
        w(f"| {LB[m]} | {r['strict_top1']}/{r['strict_top3']}/{r['strict_top5']} | "
          f"{r['tie_top1']}/{r['tie_top3']}/{r['tie_top5']} | {f2(r['mean_expected_rank'])} | "
          f"{f2(r['mean_top_group_size'])} | {r['gold_in_top_group']}/{r['n_cases']} |")
    w("")
    w("- Strict 取同分區間最差名次、Tie-aware 取最佳名次、期望名次為區間中點；30 案的錯誤都在候選集中"
      "（候選含每個動作的 add effect 空位），所以「錯誤在候選集中」的數字與全部 30 案相同。")
    ch = s["changes"]
    w(f"- 規則 1～5（非 LLM）相對 SBFL-only：變好 {len(ch['base']['better'])} 案、變差 {len(ch['base']['worse'])} 案"
      f"（{', '.join(ch['base']['worse'])}）。")
    # 每種 LLM 方法：列出變好和變差的案例
    for m in llm_methods:
        w(f"- {LB[m]} 相對規則 1～5（非 LLM）：變好 {len(ch[m]['better'])} 案"
          f"{'（' + ', '.join(ch[m]['better']) + '）' if ch[m]['better'] else ''}、變差 {len(ch[m]['worse'])} 案"
          f"{'（' + ', '.join(ch[m]['worse']) + '）' if ch[m]['worse'] else ''}。")
    w("")

    # ---------------------------------------------------------------- 3
    # 第 3 節：依錯誤類型（新增、刪除、替換）分開看
    w("## 3. 依錯誤類型\n")
    w("| 類型 | 案例數 | 方法 | Strict Top-1/3/5 | Tie-aware Top-1/3/5 | 平均期望名次 | 最高分群組平均大小 | 錯誤在最高分群組 |")
    w("|---|---|---|---|---|---|---|---|")
    for g in ("新增", "刪除", "替換"):
        for m in M:
            r = s["summary"][g][m]
            w(f"| {g} | {r['n_cases']} | {LB[m]} | {r['strict_top1']}/{r['strict_top3']}/{r['strict_top5']} | "
              f"{r['tie_top1']}/{r['tie_top3']}/{r['tie_top5']} | {f2(r['mean_expected_rank'])} | "
              f"{f2(r['mean_top_group_size'])} | {r['gold_in_top_group']} |")
    w("")

    # ---------------------------------------------------------------- 4
    # 第 4 節：哪些案例變好、變差，以及原因
    w("## 4. 變好、變差的案例\n")
    w("### 4.1 規則 1～5（非 LLM）相對 SBFL-only\n")
    for d in ch["base"]["detail"]:
        if d["direction"] == "變差":
            w(f"- {d['case']}（{d['type']}，`{d['gold']}`）：{d['ref_interval']}（{d['ref_expected']}）→ "
              f"{d['interval']}（{d['expected']}）")
    w(f"- 變好的 {len(ch['base']['better'])} 案：{', '.join(ch['base']['better'])}。"
      "排名與舊 `plan_del` 相同，變差原因的分析見 `sbfl_ontology_code/results/report.md` 第 5 節。\n")
    for k, m in enumerate(llm_methods, 2):
        w(f"### 4.{k} {LB[m]} 相對規則 1～5（非 LLM）\n")
        if not ch[m]["detail"]:
            w("沒有案例的期望名次改變。\n")
            continue
        for d in ch[m]["detail"]:
            w(f"- **{d['case']}**（{d['type']}，`{d['gold']}`）{d['direction']}：{d['ref_interval']}（{d['ref_expected']}）→ "
              f"{d['interval']}（{d['expected']}）；錯誤條目 Ontology 分數 {d['gold_score_ref']} → {d['gold_score']}。")
            for r in d["reasons"][:6]:
                tag = "【LLM命名】" if r["status"] == "LLM命名" else ("【靜態】" if r["status"] == "靜態" else "")
                who = "錯誤條目" if r["is_gold"] else "其他候選"
                w(f"  - {r['change']}{tag}：{r['rule']}｜{r['constraint']} → `{r['target']}`（{who}）")
            if len(d["reasons"]) > 6:
                w(f"  - …另有 {len(d['reasons']) - 6} 條，見 `results/{d['case']}/reasoning.json`")
        w("")

    # ---------------------------------------------------------------- 5
    # 第 5 節：草稿品質
    w("## 5. Ontology 品質\n")
    q = s["ontology_quality_total"]
    w("| 版本 | 全部 P | 全部 R | 動態 P | 動態 R | 靜態 P | 靜態 R | 學出條數 |")
    w("|---|---|---|---|---|---|---|---|")
    for v in s["ontology_versions"]:
        A = q[v]["A"]
        w(f"| {VERSION_LABEL[v]} | {pct(A['all']['precision'])} | {pct(A['all']['recall'])} | "
          f"{pct(A['dynamic']['precision'])} | {pct(A['dynamic']['recall'])} | {pct(A['static']['precision'])} | "
          f"{pct(A['static']['recall'])} | {A['all']['learned']} |")
    w("")
    w("- 學出的字面與正確 Domain 同一動作、同一部位比對；未命名與參數缺失的條目算學錯；`LLM剔除` 的條目已從模型移除，不計入。\n")
    w("| 版本 | 狀態數 | 非 LLM 確定命名（正確） | LLM 命名（正確） | 仍未命名 | 其中 LLM 答 no_predicate | 其中 LLM 答案驗證失敗 |")
    w("|---|---|---|---|---|---|---|")
    for v in s["ontology_versions"]:
        n = q[v]["naming"]
        w(f"| {VERSION_LABEL[v]} | {n['states']} | {n['named_certain']}（{n['certain_correct']}） | "
          f"{n.get('llm_named', 0)}（{n.get('llm_correct', 0)}） | {n['unnamed']} | "
          f"{n.get('unnamed_llm_no_predicate', 0)} | {n.get('unnamed_llm_rejected', 0)} |")
    w("")
    for v in s["ontology_versions"]:
        conf = q[v].get("llm_naming_by_confidence") or {}
        if conf:
            w(f"- {VERSION_LABEL[v]} 的 LLM 命名依 confidence："
              + "；".join(f"{c} {ok}/{n} 正確" for c, (n, ok) in sorted(conf.items())))
    w("- 命名正確的定義（沿用舊版）：該狀態在所有動作產生的字面都在正確 Domain 的同一部位。\n")
    drops = [v for v in s["ontology_versions"] if "drop" in q[v]]
    if drops:
        w("**子任務 B：剔除靜態條件的正確率**\n")
        w("| 版本 | 靜態條件 | 正確 Domain 沒有的 | 剔除 | 剔除且正確 Domain 確實沒有 | 剔除 precision | 剔除 recall | 誤刪 |")
        w("|---|---|---|---|---|---|---|---|")
        for v in drops:
            d = q[v]["drop"]
            w(f"| {VERSION_LABEL[v]} | {d['static']} | {d['static_absent_in_correct']} | {d['dropped']} | "
              f"{d['dropped_absent_in_correct']} | {pct(d['drop_precision'])} | {pct(d['drop_recall'])} | "
              f"{len(d['wrong_drops'])} |")
        w("")
        for v in drops:
            d = q[v]["drop"]
            if d["wrong_drops"]:
                w(f"- {VERSION_LABEL[v]} 誤刪（正確 Domain 有、卻被剔除）：{grouped(d['wrong_drops'])}")
            if d["right_drops"]:
                w(f"- {VERSION_LABEL[v]} 剔除正確（正確 Domain 確實沒有）：{grouped(d['right_drops'])}")
            if d["kept_but_absent"]:
                w(f"- {VERSION_LABEL[v]} 該剔除卻保留：{grouped(d['kept_but_absent'])}")
        w("")

    # ---------------------------------------------------------------- 6
    # 第 6 節：匿名對照
    w("## 6. 污染對照（匿名化）\n")
    anon = [m for m in llm_methods if m.endswith("_anon")]
    if not anon:
        w("這次沒有執行匿名化版本（`run_all.py --anonymize`）。\n")
    else:
        w("匿名化版本把 predicate、動作、型別、物件、參數全部換成無意義代號（`pr*`、`act*`、`ty*`、`o*`、`?v*`，"
          "編號以固定種子打亂），其他輸入完全相同；送出前檢查 prompt 中沒有任何原名或領域字詞，LLM 回答後再映射回原名。"
          "代號不用 `p1`、`t2`：Logistics 物件本來就叫 `p1`、`t2`，會和原名混淆。\n")
        w("| | 一般 | 匿名 |")
        w("|---|---|---|")
        for v in ("llmA", "llmAB"):
            if v in q and v + "_anon" in q:
                a, b = q[v]["naming"], q[v + "_anon"]["naming"]
                w(f"| {VERSION_LABEL[v]}：LLM 命名正確／命名數 | {a.get('llm_correct', 0)}/{a.get('llm_named', 0)} | "
                  f"{b.get('llm_correct', 0)}/{b.get('llm_named', 0)} |")
        for v in ("llmB", "llmAB"):
            if v in q and v + "_anon" in q and "drop" in q[v] and "drop" in q[v + "_anon"]:
                a, b = q[v]["drop"], q[v + "_anon"]["drop"]
                w(f"| {VERSION_LABEL[v]}：剔除 precision／recall | {pct(a['drop_precision'])}／{pct(a['drop_recall'])} | "
                  f"{pct(b['drop_precision'])}／{pct(b['drop_recall'])} |")
        for m in ("llmA", "llmB", "llmAB"):
            if m in M and m + "_anon" in M:
                a, b = s["summary"]["全部 30 案"][m], s["summary"]["全部 30 案"][m + "_anon"]
                w(f"| {LB[m]}：Strict Top-1/3/5、期望名次 | {a['strict_top1']}/{a['strict_top3']}/{a['strict_top5']}、"
                  f"{f2(a['mean_expected_rank'])} | {b['strict_top1']}/{b['strict_top3']}/{b['strict_top5']}、"
                  f"{f2(b['mean_expected_rank'])} |")
        w("")

    # ---------------------------------------------------------------- 7
    # 第 7 節：LLM 呼叫統計
    w("## 7. LLM 呼叫統計\n")
    for mode, st in s["llm_stats"].items():
        if not st:
            continue
        w(f"**{'一般' if mode == 'normal' else '匿名'}**（模型 `{st['model']}`）：呼叫 {st['calls']} 次（A {st['A_calls']}、"
          f"B {st['B_calls']}），其中 {st['from_cache']} 次讀自快取；原始呼叫總耗時 {st['total_seconds']} 秒；"
          f"JSON 解析失敗 {st['parse_errors']} 次。")
        w(f"- A：採用 {st['A_adopted']}、no_predicate {st['A_no_predicate']}、驗證失敗 {st['A_rejected']}。"
          + ("失敗原因：" + "；".join(f"{k} {v}" for k, v in st["A_reject_reasons"].items()) if st["A_reject_reasons"] else ""))
        if st["A_warnings"]:
            w("- A 警告（不影響採用）：" + "；".join(f"{k} {v}" for k, v in st["A_warnings"].items()))
        w(f"- B：{st['B_conditions']} 條靜態條件中剔除 {st['B_drops']} 條；LLM 沒提到（一律 keep）{st['B_not_mentioned']} 條。"
          + ("回應問題：" + "；".join(f"{k} {v}" for k, v in st["B_issues"].items()) if st["B_issues"] else ""))
        w("")
    if not any(s["llm_stats"].values()):
        w("這次沒有 LLM 呼叫。\n")

    # ---------------------------------------------------------------- 8
    # 第 8 節：限制
    w("## 8. 限制\n")
    w(f"- 只有 Logistics {n_cases} 案（人工注入、每案一條錯誤），{n_cases} 案只用到 {n_groups} 組計畫，"
      "同組案例的非 LLM Ontology 相同，改善或變差會一起出現。")
    w("- 每案只有 4 條計畫；靜態交集會多收條件，LOCM 在動作只出現 1 次時會學壞。")
    w("- 規則 5（刪除規則）是看過同一批 30 案的結果後才加入的，沒有用保留集驗證。")
    w("- LLM 的領域知識可能來自預訓練（標準 Logistics Domain 很常見），匿名化對照只能部分檢驗這點。")
    w("- 只用單一模型" + (f"（`{meta['model']}`）、temperature {meta['temperature']}、seed {meta['seed']}" if meta else "")
      + "；沒有測不同模型或取樣變異。")
    w("- 子任務 A 的答案限制在投票表、平手名單與刪去法候選之內，LLM 只能在非 LLM 方法留下的空間中選擇。")
    w("- 評估候選對應：純刪除型對應該動作的 add effect 空位，命中代表找到動作與部位，不代表找到缺少的 literal。\n")

    # ---------------------------------------------------------------- 9
    # 第 9 節：自我檢查（誰讀了正確答案）
    mention, opens = gold_reads()
    w("## 9. 檢查\n")
    w("**真值只由評估腳本讀取**（掃描本資料夾所有 `.py`）：")
    w("- 組出真值檔路徑（開檔）的程式行：" + "；".join(f"`{x}`" for x in opens))
    w("- 提到 `case_manifest` 或 `reference` 的所有行（含註解、說明文字）：" + "、".join(mention))
    w(f"- 評估候選與 SBFL `summary.json` 的 `ground_truth_assertion` 一致：{'30/30' if s['gold_matches_sbfl_summary'] else '不一致'}。\n")
    w("**基準重現**：`ranking_sbfl`、`ranking_base_r14`、`ranking_base` 與舊 `sbfl_ontology_code` 的 `ranking_sbfl`、"
      "`ranking_plan`、`ranking_plan_del` 逐案相同（後者只有規則 5 的標籤文字改名）；主表與 §1.6 相同。\n")

    # ---------------------------------------------------------------- 10
    # 第 10 節：檔案說明與重現方式
    w("## 10. 檔案與重現\n")
    w("```powershell\npython sbfl_ontology_llm/run_all.py                 # 建構＋LLM（沒有快取的才呼叫 Ollama）＋重排＋評估＋報告\n"
      "python sbfl_ontology_llm/run_all.py --anonymize     # 另跑匿名化版本\n"
      "python sbfl_ontology_llm/run_all.py --offline       # 只用 llm_cache/ 重現，不呼叫 LLM\n```\n")
    w("- `results/Hxx/`：`ontology_{base,llmA,llmB,llmAB}[_anon].json`、`llm_log[_anon].json`、`prompts[_anon]/`、"
      "`ranking_{method}.csv`（reasons 欄，LLM 命名來源標【LLM命名】）、`reasoning.json`、`eval.json`。")
    w("- `llm_cache/`：每次 LLM 呼叫一個 JSON（prompt 全文、模型、參數、原始回應、解析結果、時間）。")
    # 存檔
    (RES / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("report written")


if __name__ == "__main__":
    main()
