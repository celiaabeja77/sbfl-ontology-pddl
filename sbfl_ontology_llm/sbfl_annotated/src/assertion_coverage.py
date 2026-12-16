# 【這支程式在做什麼】看每個測試用到哪些行，再數出每一行的 ef 和 ep。
# 「用到」的定義：
#   前提  動作執行時有檢查它，就算用到（不管檢查結果是成立還是不成立）
#   效果  動作真的執行了，才算用到
# 例：load-truck 因為前提不成立而沒執行成功 → 這一步的前提算用到，效果不算用到。
"""Binary per-assertion touch spectra: precondition checked / effect applied.

No states, condition truth, unmet literals, reference, or gold are used here.
Effects are unconditional STRIPS effects: application is inferred from executed.
"""

from dataclasses import dataclass
from pathlib import Path

from .literal import _atom
from .pddl_assertions import load_domain, parse_sexpression
from .utils import DataError, read_json


# 一條測試紀錄整理後的樣子
@dataclass(frozen=True)
class CoverageTrace:
    # 測試紀錄的編號
    trace_id: str
    # 這個測試成功（True）還是失敗（False）
    passed: bool
    # 這個測試用到的所有行
    covered_assertions: frozenset
    # 題目來源、檔案路徑（只做紀錄，不影響分數）
    problem_origin: str = ""
    source_file: str = ""


# 確認欄位是 true 或 false，不是就報錯。
def _boolean(value, field):
    if type(value) is not bool:
        raise DataError(field + " must be a JSON boolean.")
    return value


# 讀出每個動作的參數，例如 load-truck 有 ?obj、?truck、?loc。
def action_parameters(text):
    root = parse_sexpression(text)
    parameters = {}
    for node in root[1:]:
        # 只看動作的部分，其他跳過
        if not isinstance(node, list) or not node or not isinstance(node[0], str) or node[0].casefold() != ":action":
            continue
        # 把動作的內容整理成可以用名稱查的表（:parameters、:precondition、:effect）
        fields = {node[index].casefold(): node[index + 1] for index in range(2, len(node), 2)}
        # 只留下 ? 開頭的參數
        parameters[node[1].casefold()] = tuple(token.casefold() for token in fields[":parameters"]
                                               if token.startswith("?"))
    return parameters


# 把一行裡的參數換成實際的物件。
# 例：(at ?obj ?loc)，這一步的 ?obj 是 p1、?loc 是 l1 → (at p1 l1)
def grounded_key(literal, assignment):
    negative, template = _atom(literal)
    grounded = []
    for token in template:
        # ? 開頭的是參數，換成實際物件；其他照抄
        if token.startswith("?"):
            if token not in assignment:
                raise DataError("Unbound action parameter: " + token)
            grounded.append(assignment[token].casefold())
        else:
            grounded.append(token)
    return negative, tuple(grounded)


# 【核心】讀一條測試紀錄，找出它用到哪些行。
def parse_coverage_trace(raw, case_id, domain, parameters, source_file=""):
    # 檢查必要的欄位都在
    if not isinstance(raw, dict):
        raise DataError("Trace JSON must be an object.")
    trace_id = raw.get("trace_id")
    if not isinstance(trace_id, str) or not trace_id:
        raise DataError("Missing trace_id; no filename inference.")
    if "test_passed" not in raw:
        raise DataError("Missing explicit test_passed label.")
    # 這個測試成功還是失敗
    passed = _boolean(raw["test_passed"], "test_passed")
    if "domain" in raw and (not isinstance(raw["domain"], str) or raw["domain"].casefold() != case_id.casefold()):
        raise DataError("Trace domain mismatch: " + trace_id)
    if not isinstance(raw.get("steps"), list):
        raise DataError("Trace steps must be a list.")
    # 依動作整理：每個動作有哪些行
    assertions_by_action = {name.casefold(): [item for item in domain.assertions if item.action == name]
                            for name in domain.action_names}
    # covered＝這個測試用到的行，一開始是空的
    covered = set()
    # 照順序看測試的每一步
    for step in raw["steps"]:
        if not isinstance(step, dict):
            raise DataError("Trace step must be an object.")
        # attempted＝有嘗試執行；executed＝真的執行了
        attempted = _boolean(step.get("attempted"), "attempted")
        executed = _boolean(step.get("executed"), "executed")
        if executed and not attempted:
            raise DataError("executed=true contradicts attempted=false.")
        # 沒有嘗試執行的步驟跳過
        if not attempted:
            continue
        # 這一步是哪個動作
        action = step.get("action_name")
        if not isinstance(action, str) or action.casefold() not in assertions_by_action:
            raise DataError("Unknown attempted action: " + str(action))
        action = action.casefold()
        # 這一步用了哪些物件
        arguments = step.get("arguments")
        if (not isinstance(arguments, list) or len(arguments) != len(parameters[action])
                or any(not isinstance(arg, str) for arg in arguments)):
            raise DataError("Wrong argument list for " + action)
        # 參數對應到實際物件，例如 ?loc → l1
        assignment = dict(zip(parameters[action], arguments))
        # 這一步檢查過哪些前提
        checked = step.get("grounded_preconditions")
        if not isinstance(checked, list):
            raise DataError("Missing grounded_preconditions check record; no action-wide fallback.")
        checked_keys = {_atom(literal) for literal in checked}
        # 確認檢查過的前提，在 Domain 的這個動作裡都找得到
        expected_keys = {grounded_key(item.literal, assignment) for item in assertions_by_action[action]
                         if item.section == "precondition"}
        if not checked_keys <= expected_keys:
            raise DataError("Checked precondition is not in the parsed action: " + action)
        # 逐行判斷有沒有用到
        for assertion in assertions_by_action[action]:
            if assertion.section == "precondition":
                # 前提：有被檢查就算用到
                if grounded_key(assertion.literal, assignment) in checked_keys:
                    covered.add(assertion.assertion_id)
            elif executed:
                # 效果（含空位）：動作真的執行了就算用到
                # Parser accepts only unconditional STRIPS effects. A no-op effect
                # is still applied; no state-difference test is used for coverage.
                covered.add(assertion.assertion_id)
    origin = raw.get("problem_origin", "")
    if not isinstance(origin, str):
        raise DataError("problem_origin must be a string.")
    return CoverageTrace(trace_id, passed, frozenset(covered), origin, source_file)


# （Logistics 的流程沒有用到這個函式）
def load_case_coverage(project, case_id):
    folder = Path(project) / "data" / case_id
    text = (folder / "domain.pddl").read_text(encoding="utf-8-sig")
    domain = load_domain(folder / "domain.pddl")
    parameters = action_parameters(text)
    files = sorted((folder / "traces").glob("*.json"))
    if not files:
        raise FileNotFoundError("no trace files found")
    traces = []
    seen = set()
    for path in files:
        try:
            trace = parse_coverage_trace(read_json(path), case_id, domain, parameters, path.name)
        except (ValueError, KeyError) as error:
            raise DataError(path.name + ": " + str(error)) from error
        if trace.trace_id in seen:
            raise DataError("Duplicate trace_id: " + trace.trace_id)
        seen.add(trace.trace_id)
        traces.append(trace)
    coverage = {item.assertion_id: tuple(int(item.assertion_id in trace.covered_assertions) for trace in traces)
                for item in domain.assertions}
    return domain, tuple(traces), coverage


# 【核心】數出每一行的 ef 和 ep。
def count_spectrum(coverage, traces):
    # F＝失敗的測試總數
    F = sum(not trace.passed for trace in traces)
    counts = {}
    # vector＝這一行在每個測試有沒有被用到，例如 (1, 1, 0, 0)
    for assertion_id, vector in coverage.items():
        if len(vector) != len(traces) or any(type(value) is not int or value not in (0, 1) for value in vector):
            raise DataError("Coverage must contain one integer 0/1 per trace.")
        counts[assertion_id] = {
            # ef＝有幾個失敗的測試用到這一行
            "ef": sum(value for value, trace in zip(vector, traces) if not trace.passed),
            # ep＝有幾個成功的測試用到這一行
            "ep": sum(value for value, trace in zip(vector, traces) if trace.passed),
            "total_failure_traces": F,
        }
    return counts
