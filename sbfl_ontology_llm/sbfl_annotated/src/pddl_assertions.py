# 【這支程式在做什麼】把 Domain 檔拆成一行一行的前提和效果，每一行就是一個嫌疑候選。
# 只拆文字，不執行動作。遇到不支援的寫法就報錯，不會默默漏掉。
"""Parse STRIPS conjunctions into occurrence IDs without a PDDL dependency.

This parser extracts syntax; it never executes actions or reasons about states.
Unsupported PDDL constructs fail explicitly rather than losing assertions.
"""

from dataclasses import dataclass
from pathlib import Path

from .utils import DataError


# 一個候選（Domain 裡的一行前提或效果）
@dataclass(frozen=True)
class Assertion:
    # 編號，例如 LOAD-TRUCK.precondition[1]（load-truck 的第 1 條前提）
    assertion_id: str
    # 屬於哪個動作
    action: str
    # 是前提（precondition）還是效果（effect）
    section: str
    # 第幾條
    index: int
    # 細分類型：肯定前提、否定前提、新增效果、刪除效果
    component_type: str
    # 內容，例如 (OBJ ?obj)
    literal: str


# 整個 Domain：所有動作的名稱、所有候選
@dataclass(frozen=True)
class DomainAssertions:
    action_names: tuple
    assertions: tuple


# 把文字切成一個個的字和括號，並去掉 PDDL 的註解（; 開頭）。
def tokenize(text):
    """Parentheses and atoms, with semicolon comments removed by a lexer."""
    tokens, atom = [], []
    comment = False
    for char in text:
        # 正在註解裡：跳過，直到換行
        if comment:
            if char in "\r\n":
                comment = False
            continue
        # 遇到 ;，後面是註解
        if char == ";":
            if atom:
                tokens.append("".join(atom))
                atom = []
            comment = True
        elif char in "()" or char.isspace():
            # 遇到括號或空白，代表前一個字結束了
            if atom:
                tokens.append("".join(atom))
                atom = []
            if char in "()":
                tokens.append(char)
        else:
            # 其他字元：接在目前這個字後面
            atom.append(char)
    # 最後一個字
    if atom:
        tokens.append("".join(atom))
    return tokens


# 把括號轉成一層一層的清單。
# 例：(and (a) (b)) → ["and", ["a"], ["b"]]
def parse_sexpression(text):
    roots, stack = [], []
    for token in tokenize(text):
        if token == "(":
            # 遇到 (，開一層新的
            node = []
            (stack[-1] if stack else roots).append(node)
            stack.append(node)
        elif token == ")":
            # 遇到 )，關掉這一層
            if not stack:
                raise DataError("Unexpected closing parenthesis in PDDL.")
            stack.pop()
        else:
            if not stack:
                raise DataError("PDDL atom outside parentheses.")
            stack[-1].append(token)
    # 檢查：括號都有關好，而且最外層是 (define ...)
    if stack:
        raise DataError("Unclosed parenthesis in PDDL.")
    if (len(roots) != 1 or not roots[0] or not isinstance(roots[0][0], str)
            or roots[0][0].lower() != "define"):
        raise DataError("Expected one (define ...) PDDL expression.")
    return roots[0]


# 反過來，把清單變回文字。
def format_sexpression(node):
    return "(" + " ".join(format_sexpression(item) if isinstance(item, list) else item
                           for item in node) + ")"


# 把一整段條件拆成一條一條，並記下每條有沒有 not。
def _literals(expression, predicates):
    if not isinstance(expression, list):
        raise DataError("Expected a parenthesized assertion expression.")
    if not expression:
        return []
    head = expression[0]
    if not isinstance(head, str):
        raise DataError("Invalid assertion head.")
    # 遇到 and，把裡面的每一條都拆出來
    if head.lower() == "and":
        return [literal for child in expression[1:] for literal in _literals(child, predicates)]
    # negative＝這一條有沒有 not
    negative = head.lower() == "not"
    if negative:
        if len(expression) != 2 or not isinstance(expression[1], list):
            raise DataError("Expected (not (predicate ...)).")
        atom = expression[1]
    else:
        atom = expression
    # 不支援的寫法，或沒宣告過的 predicate，就報錯
    if (not atom or not isinstance(atom[0], str) or atom[0].lower() not in predicates
            or any(not isinstance(item, str) for item in atom)):
        raise DataError("Unsupported PDDL construct or undeclared predicate: "
                        + format_sexpression(expression))
    return [(expression, negative)]


# 【核心】拆出 Domain 裡所有的前提和效果。
def extract_assertions(text):
    root = parse_sexpression(text)
    # 先讀出 Domain 宣告了哪些 predicate
    # PDDL keywords are case-insensitive; preserve action/predicate source spelling.
    declarations = [node for node in root[1:] if isinstance(node, list) and node
                    and isinstance(node[0], str) and node[0].lower() == ":predicates"]
    if len(declarations) != 1:
        raise DataError("Expected one :predicates declaration.")
    predicates = set()
    for declaration in declarations[0][1:]:
        if not isinstance(declaration, list) or not declaration or not isinstance(declaration[0], str):
            raise DataError("Invalid predicate declaration.")
        predicates.add(declaration[0].lower())
    actions, assertions = [], []
    # 逐個動作處理
    for node in root[1:]:
        if not isinstance(node, list) or not node or not isinstance(node[0], str):
            continue
        if node[0].lower() == ":durative-action":
            raise DataError("Durative actions are unsupported by this STRIPS assertion parser.")
        if node[0].lower() != ":action":
            continue
        if len(node) < 2 or not isinstance(node[1], str):
            raise DataError("Missing action name.")
        action = node[1]
        # 動作名稱不能重複
        if action.lower() in {name.lower() for name in actions}:
            raise DataError("Duplicate action name: " + action)
        actions.append(action)
        # 讀出這個動作的參數、前提、效果
        properties = {}
        if (len(node) - 2) % 2:
            raise DataError("Malformed action properties: " + action)
        for offset in range(2, len(node), 2):
            key = node[offset]
            if not isinstance(key, str) or not key.startswith(":"):
                raise DataError("Invalid action property: " + action)
            key = key.lower()
            if key in properties or key not in {":parameters", ":precondition", ":effect"}:
                raise DataError("Duplicate or unsupported action property: " + key)
            properties[key] = node[offset + 1]
        # 前提和效果各自拆成一條一條
        for section in ("precondition", "effect"):
            if ":" + section not in properties:
                raise DataError("Missing :" + section + " in " + action)
            for index, (literal, negative) in enumerate(
                    _literals(properties[":" + section], predicates), start=1):
                # 判斷類型。前提：有 not 是否定前提；效果：有 not 是刪除效果，沒有 not 是新增效果
                component = ("precondition_negative" if negative else "precondition_positive") \
                    if section == "precondition" else ("delete_effect" if negative else "add_effect")
                # 編好號，加進候選清單
                assertions.append(Assertion(f"{action}.{section}[{index}]", action, section,
                                            index, component, format_sexpression(literal)))
    if not actions:
        raise DataError("No :action definitions found.")
    return DomainAssertions(tuple(actions), tuple(assertions))


# 讀 Domain 檔，拆成候選清單。
def load_domain(path):
    return extract_assertions(Path(path).read_text(encoding="utf-8-sig"))
