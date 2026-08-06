from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TextIO


@dataclass(frozen=True)
class MarketRow:
    date: date
    futures_close: float
    index_close: float


def load_csv(path: str | Path) -> list[MarketRow]:
    try:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as source:
            return load_csv_stream(source)
    except OSError as exc:
        raise ValueError(f"無法讀取 CSV: {exc}") from exc


def load_csv_stream(source: TextIO) -> list[MarketRow]:
    rows: list[MarketRow] = []
    required = {"date", "futures_close", "index_close"}
    reader = csv.DictReader(source)
    if reader.fieldnames is None or not required.issubset(reader.fieldnames):
        missing = sorted(required.difference(reader.fieldnames or []))
        raise ValueError(f"CSV 缺少必要欄位: {', '.join(missing)}")
    for line, raw in enumerate(reader, start=2):
        try:
            parsed_date = date.fromisoformat(raw["date"].strip())
            futures = float(raw["futures_close"])
            index = float(raw["index_close"])
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f"第 {line} 行資料格式錯誤") from exc
        if not all(math.isfinite(value) and value > 0 for value in (futures, index)):
            raise ValueError(f"第 {line} 行價格必須是大於零的有限數")
        rows.append(MarketRow(parsed_date, futures, index))
    rows.sort(key=lambda row: row.date)
    if len({row.date for row in rows}) != len(rows):
        raise ValueError("CSV 含有重複日期")
    return rows
