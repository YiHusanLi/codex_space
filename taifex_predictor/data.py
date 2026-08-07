from __future__ import annotations

import csv
import math
from dataclasses import dataclass, fields
from datetime import date
from pathlib import Path
from typing import TextIO

EXTENDED_FIELDS = (
    "futures_volume", "futures_open_interest", "foreign_futures_net_oi",
    "put_call_volume_ratio", "put_call_oi_ratio", "taiwan_vix",
    "foreign_stock_net_buy", "tx_night_return",
)
BASE_FIELDS = ("date", "futures_close", "index_close")


@dataclass(frozen=True)
class MarketRow:
    date: date
    futures_close: float
    index_close: float
    futures_volume: float | None = None
    futures_open_interest: float | None = None
    foreign_futures_net_oi: float | None = None
    put_call_volume_ratio: float | None = None
    put_call_oi_ratio: float | None = None
    taiwan_vix: float | None = None
    foreign_stock_net_buy: float | None = None
    tx_night_return: float | None = None


def feature_profile(rows: list[MarketRow]) -> str:
    return "extended" if rows and all(getattr(row, name) is not None for row in rows for name in EXTENDED_FIELDS) else "baseline"


def load_csv(path: str | Path) -> list[MarketRow]:
    try:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as source:
            return load_csv_stream(source)
    except OSError as exc:
        raise ValueError(f"無法讀取 CSV: {exc}") from exc


def _number(raw: dict[str, str], name: str, line: int, *, positive: bool = False, nonnegative: bool = False) -> float:
    try:
        value = float(raw[name])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"第 {line} 行欄位 {name} 必須是數字") from exc
    if not math.isfinite(value):
        raise ValueError(f"第 {line} 行欄位 {name} 必須是有限數")
    if positive and value <= 0:
        raise ValueError(f"第 {line} 行欄位 {name} 必須大於零")
    if nonnegative and value < 0:
        raise ValueError(f"第 {line} 行欄位 {name} 不可小於零")
    return value


def load_csv_stream(source: TextIO) -> list[MarketRow]:
    reader = csv.DictReader(source)
    headers = set(reader.fieldnames or [])
    missing_base = [name for name in BASE_FIELDS if name not in headers]
    if missing_base:
        raise ValueError(f"CSV 第 1 行缺少必要欄位: {', '.join(missing_base)}")
    present_extended = [name for name in EXTENDED_FIELDS if name in headers]
    if present_extended and len(present_extended) != len(EXTENDED_FIELDS):
        missing = [name for name in EXTENDED_FIELDS if name not in headers]
        raise ValueError(f"CSV 第 1 行 extended 欄位不完整，缺少: {', '.join(missing)}")
    extended = len(present_extended) == len(EXTENDED_FIELDS)
    rows: list[MarketRow] = []
    date_lines: dict[date, int] = {}
    for line, raw in enumerate(reader, start=2):
        try:
            parsed_date = date.fromisoformat(raw["date"].strip())
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f"第 {line} 行欄位 date 必須是 YYYY-MM-DD") from exc
        if parsed_date in date_lines:
            raise ValueError(f"第 {line} 行欄位 date 重複日期 {parsed_date.isoformat()}（首次出現在第 {date_lines[parsed_date]} 行）")
        date_lines[parsed_date] = line
        values: dict[str, object] = {
            "date": parsed_date,
            "futures_close": _number(raw, "futures_close", line, positive=True),
            "index_close": _number(raw, "index_close", line, positive=True),
        }
        if extended:
            for name in EXTENDED_FIELDS:
                values[name] = _number(
                    raw, name, line,
                    positive=name in {"futures_volume", "futures_open_interest", "taiwan_vix"},
                    nonnegative=name in {"put_call_volume_ratio", "put_call_oi_ratio"},
                )
        rows.append(MarketRow(**values))
    rows.sort(key=lambda row: row.date)
    return rows
