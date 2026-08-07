from __future__ import annotations

import statistics
from .backtest import BacktestConfig, run_backtest
from .data import MarketRow


def analyze(rows: list[MarketRow], min_train: int = 120, target_accuracy: float = .90, confidence_threshold: float | None = .60) -> dict[str, object]:
    report = run_backtest(rows, config=BacktestConfig(min_train=min_train, target_accuracy=target_accuracy, confidence_threshold=confidence_threshold))
    closes = sorted(row.index_close for row in rows[-20:]); current = rows[-1].index_close
    support = statistics.fmean(closes[:3]); resistance = statistics.fmean(closes[-3:])
    tolerance = max(current * .005, statistics.pstdev(closes) * .15)
    alerts = []
    if abs(current-support) <= tolerance: alerts.append("接近支撐區")
    if abs(current-resistance) <= tolerance: alerts.append("接近壓力區")
    report.update({"as_of_date": rows[-1].date.isoformat(), "current_index": current,
        "direction": report["latest_signal"], "support": support, "resistance": resistance,
        "support_zone": [support-tolerance, support+tolerance], "resistance_zone": [resistance-tolerance, resistance+tolerance], "alerts": alerts})
    return report
