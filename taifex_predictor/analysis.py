from __future__ import annotations

import statistics
from dataclasses import asdict

from .backtest import run_backtest
from .data import MarketRow


def analyze(rows: list[MarketRow], min_train: int = 120, target_accuracy: float = 0.90) -> dict[str, object]:
    """Return prediction, historical win rates, and close-price support/resistance zones."""
    if not 0.0 < target_accuracy <= 1.0:
        raise ValueError("target_accuracy 必須大於 0 且小於或等於 1")
    result = run_backtest(rows, min_train)
    lookback = rows[-20:]
    closes = sorted(row.index_close for row in lookback)
    zone_size = min(3, len(closes))
    support = statistics.fmean(closes[:zone_size])
    resistance = statistics.fmean(closes[-zone_size:])
    current = rows[-1].index_close
    tolerance = max(current * 0.005, statistics.pstdev(closes) * 0.15)

    alerts: list[str] = []
    if abs(current - support) <= tolerance:
        alerts.append("接近支撐區")
    if abs(current - resistance) <= tolerance:
        alerts.append("接近壓力區")
    probability_up = result.latest_probability_up
    report = asdict(result)
    report.update(
        {
            "as_of_date": rows[-1].date.isoformat(),
            "current_index": current,
            "direction": "看漲" if probability_up >= 0.5 else "看跌",
            "confidence": max(probability_up, 1.0 - probability_up),
            "support": support,
            "resistance": resistance,
            "support_zone": [support - tolerance, support + tolerance],
            "resistance_zone": [resistance - tolerance, resistance + tolerance],
            "alerts": alerts,
            "target_accuracy": target_accuracy,
            "passed": result.accuracy >= target_accuracy,
        }
    )
    return report
