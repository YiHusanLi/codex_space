from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

from .data import MarketRow


@dataclass(frozen=True)
class Example:
    features: tuple[float, ...]
    label: int
    prediction_date: str


@dataclass(frozen=True)
class BacktestResult:
    accuracy: float
    correct: int
    predictions: int
    first_prediction_date: str
    last_prediction_date: str


def _examples(rows: list[MarketRow], window: int = 5) -> list[Example]:
    examples: list[Example] = []
    for current in range(window, len(rows) - 1):
        prior = rows[current - 1]
        row = rows[current]
        start = rows[current - window]
        index_returns = [
            math.log(rows[pos].index_close / rows[pos - 1].index_close)
            for pos in range(current - window + 1, current + 1)
        ]
        basis = (row.futures_close - row.index_close) / row.index_close
        prior_basis = (prior.futures_close - prior.index_close) / prior.index_close
        features = (
            math.log(row.futures_close / prior.futures_close),
            math.log(row.index_close / prior.index_close),
            basis,
            basis - prior_basis,
            math.log(row.futures_close / start.futures_close),
            math.log(row.index_close / start.index_close),
            statistics.pstdev(index_returns),
        )
        label = int(rows[current + 1].index_close > row.index_close)
        examples.append(Example(features, label, rows[current + 1].date.isoformat()))
    return examples


def _fit_predict(train: list[Example], features: tuple[float, ...]) -> int:
    dimensions = len(features)
    means = [statistics.fmean(item.features[j] for item in train) for j in range(dimensions)]
    scales = [statistics.pstdev(item.features[j] for item in train) for j in range(dimensions)]

    def standardize(values: tuple[float, ...]) -> list[float]:
        return [
            (value - means[j]) / scales[j] if scales[j] > 1e-12 else 0.0
            for j, value in enumerate(values)
        ]

    matrix = [standardize(item.features) for item in train]
    weights = [0.0] * (dimensions + 1)
    regularization = 0.01
    for iteration in range(300):
        gradient = [0.0] * len(weights)
        for vector, item in zip(matrix, train):
            score = weights[0] + sum(weight * value for weight, value in zip(weights[1:], vector))
            probability = 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, score))))
            error = probability - item.label
            gradient[0] += error
            for j, value in enumerate(vector, start=1):
                gradient[j] += error * value
        rate = 0.2 / math.sqrt(iteration + 1)
        weights[0] -= rate * gradient[0] / len(train)
        for j in range(1, len(weights)):
            weights[j] -= rate * (gradient[j] / len(train) + regularization * weights[j])

    vector = standardize(features)
    score = weights[0] + sum(weight * value for weight, value in zip(weights[1:], vector))
    return int(score >= 0.0)


def run_backtest(rows: list[MarketRow], min_train: int = 120) -> BacktestResult:
    if min_train < 20:
        raise ValueError("min_train 必須至少為 20")
    examples = _examples(rows)
    if len(examples) <= min_train:
        required = min_train + 7
        raise ValueError(f"資料不足：至少需要 {required} 筆，實際為 {len(rows)} 筆")

    correct = 0
    tested = examples[min_train:]
    for offset, test in enumerate(tested, start=min_train):
        prediction = _fit_predict(examples[:offset], test.features)
        correct += int(prediction == test.label)
    return BacktestResult(
        accuracy=correct / len(tested),
        correct=correct,
        predictions=len(tested),
        first_prediction_date=tested[0].prediction_date,
        last_prediction_date=tested[-1].prediction_date,
    )
