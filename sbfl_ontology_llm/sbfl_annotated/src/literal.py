# 【這支程式在做什麼】把單獨一條的文字轉成好比對的格式。
# 例：(not (at p1 l1)) → 有 not、內容是 (at, p1, l1)
"""S-expression literal syntax only; no state evaluation."""

from .pddl_assertions import tokenize


# 轉換一條，回傳（有沒有 not、內容）。
def _atom(text):
    if not isinstance(text, str):
        raise ValueError("Literal must be a string.")
    # 拆括號，括號不對就報錯
    roots, stack = [], []
    for token in tokenize(text):
        if token == "(":
            node = []
            (stack[-1] if stack else roots).append(node)
            stack.append(node)
        elif token == ")":
            if not stack:
                raise ValueError("Unbalanced literal: " + text)
            stack.pop()
        elif stack:
            stack[-1].append(token)
        else:
            raise ValueError("Atom outside literal parentheses: " + text)
    if stack or len(roots) != 1 or not roots[0]:
        raise ValueError("Expected one balanced literal: " + text)
    parts = roots[0]
    # 看有沒有 not，有的話取出裡面的內容
    negative = isinstance(parts[0], str) and parts[0].casefold() == "not"
    if negative:
        if len(parts) != 2 or not isinstance(parts[1], list):
            raise ValueError("Expected (not (predicate ...)).")
        parts = parts[1]
    # 只能是單獨一條，不能是 and、or 這類組合
    if (not parts or any(not isinstance(token, str) for token in parts)
            or parts[0].casefold() in {"and", "or", "not", "when", "forall", "exists", "="}):
        raise ValueError("Expected an atomic literal: " + text)
    # 全部轉小寫，方便比對
    return negative, tuple(token.casefold() for token in parts)
