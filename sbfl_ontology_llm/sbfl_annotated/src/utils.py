# 【這支程式在做什麼】讀檔、存檔的小工具，其他程式都會用到。
"""Small file helpers; runtime never follows paths embedded in raw metadata."""

import csv
import json
from pathlib import Path


# 資料有問題時丟出的錯誤。
class DataError(ValueError):
    """Invalid or inconsistent experiment input."""


# 讀 JSON 檔。
def read_json(path):
    with Path(path).open(encoding="utf-8-sig") as handle:
        return json.load(handle)


# 存成 JSON 檔，資料夾不存在會自動建立。
def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# 存成 CSV 檔，資料夾不存在會自動建立。
def write_csv(path, fieldnames, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        for row in rows:
            # True／False 統一寫成小寫的 true／false
            writer.writerow({key: str(value).lower() if isinstance(value, bool) else value
                             for key, value in row.items()})
