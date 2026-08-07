from __future__ import annotations

import math
import statistics
from dataclasses import asdict, dataclass

from .data import EXTENDED_FIELDS, MarketRow, feature_profile

PREDICTION_CUTOFF = "下一交易日 08:30（使用前一交易日正式公布資料及截至 05:00 夜盤）"
MOMENTUM_WINDOWS = (1, 3, 5, 10, 20)
VOLATILITY_WINDOWS = (5, 10, 20)
REGULARIZATIONS = (0.001, 0.01, 0.1, 1.0)
CONFIDENCE_THRESHOLDS = (0.55, 0.60, 0.65)


@dataclass(frozen=True)
class BacktestConfig:
    min_train: int = 120
    confidence_threshold: float | None = 0.60
    target_accuracy: float = 0.90
    min_coverage: float = 0.10
    min_effective_predictions: int = 20
    tune_every: int = 20


@dataclass(frozen=True)
class Example:
    features: dict[str, float]
    label: int
    prediction_date: str


@dataclass(frozen=True)
class Prediction:
    prediction_date: str
    probability_up: float
    actual: int
    forced_prediction: int
    signal: str
    correct: bool


def _returns(rows: list[MarketRow], current: int, field: str, window: int) -> float:
    return math.log(getattr(rows[current], field) / getattr(rows[current - window], field))


def _rolling_z(rows: list[MarketRow], current: int, field: str, window: int = 20) -> float:
    start = max(0, current - window + 1)
    values = [float(getattr(row, field)) for row in rows[start : current + 1]]
    deviation = statistics.pstdev(values)
    return (values[-1] - statistics.fmean(values)) / deviation if deviation > 1e-12 else 0.0


def build_features(rows: list[MarketRow], current: int) -> dict[str, float]:
    row, prior = rows[current], rows[current - 1]
    result = {
        "futures_return_1": _returns(rows, current, "futures_close", 1),
        "index_return_1": _returns(rows, current, "index_close", 1),
        "basis": (row.futures_close - row.index_close) / row.index_close,
        "basis_change": ((row.futures_close - row.index_close) / row.index_close) - ((prior.futures_close - prior.index_close) / prior.index_close),
        "futures_index_direction_agree": float((row.futures_close > prior.futures_close) == (row.index_close > prior.index_close)),
    }
    for window in MOMENTUM_WINDOWS:
        result[f"futures_momentum_{window}"] = _returns(rows, current, "futures_close", window)
        result[f"index_momentum_{window}"] = _returns(rows, current, "index_close", window)
    for window in VOLATILITY_WINDOWS:
        daily = [_returns(rows, pos, "index_close", 1) for pos in range(current - window + 1, current + 1)]
        result[f"index_volatility_{window}"] = statistics.pstdev(daily)
    if feature_profile(rows) == "extended":
        assert all(getattr(row, name) is not None and getattr(prior, name) is not None for name in EXTENDED_FIELDS)
        result.update({
            "volume_change": row.futures_volume / prior.futures_volume - 1,
            "oi_change": row.futures_open_interest / prior.futures_open_interest - 1,
            "foreign_futures_net_oi_change": row.foreign_futures_net_oi - prior.foreign_futures_net_oi,
            "foreign_futures_net_oi_sum_3": sum(r.foreign_futures_net_oi for r in rows[current-2:current+1]),
            "foreign_futures_net_oi_sum_5": sum(r.foreign_futures_net_oi for r in rows[current-4:current+1]),
            "foreign_stock_net_buy_sum_3": sum(r.foreign_stock_net_buy for r in rows[current-2:current+1]),
            "foreign_stock_net_buy_sum_5": sum(r.foreign_stock_net_buy for r in rows[current-4:current+1]),
            "put_call_volume_ratio_change": row.put_call_volume_ratio - prior.put_call_volume_ratio,
            "put_call_oi_ratio_change": row.put_call_oi_ratio - prior.put_call_oi_ratio,
            "taiwan_vix_change": row.taiwan_vix / prior.taiwan_vix - 1,
            "tx_night_return": row.tx_night_return,
            "day_night_direction_agree": float((row.tx_night_return >= 0) == (row.futures_close >= prior.futures_close)),
            "volume_price_interaction": (row.futures_volume / prior.futures_volume - 1) * result["futures_return_1"],
            "oi_price_interaction": (row.futures_open_interest / prior.futures_open_interest - 1) * result["futures_return_1"],
        })
        for field in EXTENDED_FIELDS:
            result[f"{field}_z20"] = _rolling_z(rows, current, field)
    return result


def make_examples(rows: list[MarketRow]) -> tuple[list[Example], int]:
    warmup = 20
    examples = [Example(build_features(rows, i), int(rows[i + 1].index_close > rows[i].index_close), rows[i].date.isoformat()) for i in range(warmup, len(rows) - 1)]
    return examples, min(warmup, len(rows))


def _feature_names(example: Example, momentum: int, volatility: int) -> list[str]:
    names = []
    for name in example.features:
        if name.startswith(("futures_momentum_", "index_momentum_")):
            if name.endswith(f"_{momentum}"): names.append(name)
        elif name.startswith("index_volatility_"):
            if name.endswith(f"_{volatility}"): names.append(name)
        else:
            names.append(name)
    return names


def _fit(train: list[Example], names: list[str], regularization: float) -> tuple[list[float], list[float], list[float]]:
    means = [statistics.fmean(item.features[name] for item in train) for name in names]
    scales = [statistics.pstdev(item.features[name] for item in train) for name in names]
    matrix = [[(item.features[n] - means[j]) / scales[j] if scales[j] > 1e-12 else 0.0 for j, n in enumerate(names)] for item in train]
    weights = [0.0] * (len(names) + 1)
    for iteration in range(80):
        gradient = [0.0] * len(weights)
        for vector, item in zip(matrix, train):
            score = weights[0] + sum(w * x for w, x in zip(weights[1:], vector))
            probability = 1 / (1 + math.exp(-max(-35, min(35, score))))
            gradient[0] += probability - item.label
            for j, value in enumerate(vector, 1): gradient[j] += (probability - item.label) * value
        rate = 0.2 / math.sqrt(iteration + 1)
        weights[0] -= rate * gradient[0] / len(train)
        for j in range(1, len(weights)): weights[j] -= rate * (gradient[j] / len(train) + regularization * weights[j])
    return weights, means, scales


def _probability(model: tuple[list[float], list[float], list[float]], item: Example, names: list[str]) -> float:
    weights, means, scales = model
    vector = [(item.features[n] - means[j]) / scales[j] if scales[j] > 1e-12 else 0.0 for j, n in enumerate(names)]
    score = weights[0] + sum(w * x for w, x in zip(weights[1:], vector))
    return 1 / (1 + math.exp(-max(-35, min(35, score))))


def _select(train: list[Example], configured_threshold: float | None) -> tuple[int, int, float, float]:
    split = max(20, int(len(train) * 0.8)); validation = train[split:]
    if not validation: return 5, 5, 0.01, configured_threshold or 0.60
    best = None
    for momentum in MOMENTUM_WINDOWS:
        for volatility in VOLATILITY_WINDOWS:
            names = _feature_names(train[0], momentum, volatility)
            for regularization in REGULARIZATIONS:
                model = _fit(train[:split], names, regularization)
                probabilities = [_probability(model, item, names) for item in validation]
                brier = statistics.fmean((p - item.label) ** 2 for p, item in zip(probabilities, validation))
                candidate = (brier, momentum, volatility, regularization)
                if best is None or candidate < best: best = candidate
    assert best is not None
    threshold = configured_threshold
    if threshold is None:
        _, momentum, volatility, regularization = best
        names = _feature_names(train[0], momentum, volatility)
        model = _fit(train[:split], names, regularization)
        probabilities = [_probability(model, item, names) for item in validation]
        threshold_scores = []
        for value in CONFIDENCE_THRESHOLDS:
            selected = [(p, item) for p, item in zip(probabilities, validation) if p >= value or p <= 1-value]
            accuracy = sum(int((p >= .5) == item.label) for p, item in selected) / len(selected) if selected else 0
            threshold_scores.append((accuracy, len(selected), -value, value))
        threshold = max(threshold_scores)[3]
    return best[1], best[2], best[3], threshold


def _signal(probability: float, threshold: float) -> str:
    if probability >= threshold: return "看漲"
    if probability <= 1 - threshold: return "看跌"
    return "訊號不明"


def _balanced(confusion: dict[str, int]) -> float:
    tpr = confusion["true_positive"] / (confusion["true_positive"] + confusion["false_negative"]) if confusion["true_positive"] + confusion["false_negative"] else 0
    tnr = confusion["true_negative"] / (confusion["true_negative"] + confusion["false_positive"]) if confusion["true_negative"] + confusion["false_positive"] else 0
    return (tpr + tnr) / 2


def run_backtest(rows: list[MarketRow], min_train: int = 120, *, config: BacktestConfig | None = None) -> dict[str, object]:
    config = config or BacktestConfig(min_train=min_train)
    if config.min_train < 20: raise ValueError("min_train 必須至少為 20")
    if not 0 < config.target_accuracy <= 1: raise ValueError("target_accuracy 必須大於 0 且小於或等於 1")
    if config.confidence_threshold is not None and not .5 <= config.confidence_threshold <= 1: raise ValueError("confidence_threshold 必須介於 0.5 與 1")
    examples, skipped = make_examples(rows)
    if len(examples) <= config.min_train: raise ValueError(f"資料不足：至少需要 {config.min_train + 22} 筆，實際為 {len(rows)} 筆")
    predictions: list[Prediction] = []; params = None; model = None; names: list[str] = []
    for offset in range(config.min_train, len(examples)):
        train, test = examples[:offset], examples[offset]
        if params is None or (offset - config.min_train) % config.tune_every == 0:
            params = _select(train, config.confidence_threshold)
        momentum, volatility, regularization, threshold = params
        names = _feature_names(train[0], momentum, volatility); model = _fit(train, names, regularization)
        probability = _probability(model, test, names); forced = int(probability >= .5); signal = _signal(probability, threshold)
        predictions.append(Prediction(test.prediction_date, probability, test.label, forced, signal, forced == test.label))
    assert params is not None and model is not None
    momentum, volatility, regularization, threshold = params
    correct = sum(p.correct for p in predictions); signaled = [p for p in predictions if p.signal != "訊號不明"]
    signal_correct = sum(p.correct for p in signaled)
    confusion = {"true_positive": 0, "true_negative": 0, "false_positive": 0, "false_negative": 0}
    for p in predictions:
        key = ("true_" if p.correct else "false_") + ("positive" if p.forced_prediction else "negative")
        confusion[key] += 1
    streak = maximum = 0
    for p in predictions: streak = 0 if p.correct else streak + 1; maximum = max(maximum, streak)
    latest = Example(build_features(rows, len(rows)-1), 0, "next_session")
    latest_model = _fit(examples, names, regularization)
    latest_probability = _probability(latest_model, latest, names)
    coefficients = dict(zip(names, latest_model[0][1:]))
    bins = []
    for lower in (0, .2, .4, .6, .8):
        group = [p for p in predictions if lower <= p.probability_up < lower + .2 or (lower == .8 and p.probability_up == 1)]
        bins.append({"range": f"{lower:.1f}-{lower+.2:.1f}", "count": len(group), "mean_probability": statistics.fmean(p.probability_up for p in group) if group else None, "observed_up_rate": statistics.fmean(p.actual for p in group) if group else None})
    signal_accuracy = signal_correct / len(signaled) if signaled else 0.0; coverage = len(signaled) / len(predictions)
    passed = signal_accuracy >= config.target_accuracy and coverage >= config.min_coverage and len(signaled) >= config.min_effective_predictions
    recent_signaled = signaled[-20:]
    return {
        "feature_profile": feature_profile(rows), "prediction_cutoff": PREDICTION_CUTOFF,
        "accuracy": correct/len(predictions), "balanced_accuracy": _balanced(confusion), "signal_accuracy": signal_accuracy,
        "coverage": coverage, "correct": correct, "predictions": len(predictions),
        "bullish_predictions": sum(p.signal == "看漲" for p in predictions), "bearish_predictions": sum(p.signal == "看跌" for p in predictions),
        "no_signal_count": sum(p.signal == "訊號不明" for p in predictions),
        "recent_accuracy": sum(p.correct for p in recent_signaled)/len(recent_signaled) if recent_signaled else 0.0,
        "max_consecutive_errors": maximum, "latest_probability_up": latest_probability, "latest_signal": _signal(latest_probability, threshold),
        "confidence": max(latest_probability, 1-latest_probability), "brier_score": statistics.fmean((p.probability_up-p.actual)**2 for p in predictions),
        "first_prediction_date": predictions[0].prediction_date, "last_prediction_date": predictions[-1].prediction_date,
        "selected_regularization": regularization, "selected_confidence_threshold": threshold,
        "selected_momentum_windows": [momentum], "selected_volatility_windows": [volatility],
        "target_accuracy": config.target_accuracy, "passed": passed, "confusion_matrix": confusion,
        "coefficients": coefficients, "calibration": bins, "data_rows": len(rows), "skipped_feature_rows": skipped,
        "minimum_coverage": config.min_coverage, "minimum_effective_predictions": config.min_effective_predictions,
        "prediction_records": [asdict(p) for p in predictions],
    }
