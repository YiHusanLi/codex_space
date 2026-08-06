#!/usr/bin/env python3
"""Backtest a defined-risk bull put spread from point-in-time option quotes."""

import argparse
import csv
import math
from collections import deque
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


REQUIRED = {
    "date", "expiry", "underlying", "underlying_close", "sma200",
    "strike", "option_type", "bid", "ask", "delta", "iv",
}


@dataclass(frozen=True)
class Quote:
    day: date
    expiry: date
    underlying: str
    spot: float
    sma200: float
    strike: float
    bid: float
    ask: float
    delta: float
    iv: float

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2


@dataclass
class Position:
    opened: date
    expiry: date
    short_strike: float
    long_strike: float
    contracts: int
    credit: float
    entry_fees: float


@dataclass(frozen=True)
class Config:
    initial_cash: float = 100000
    risk_per_trade: float = 0.01
    min_iv_rank: float = 50
    short_delta: float = 0.25
    spread_width: float = 5
    min_dte: int = 30
    max_dte: int = 60
    target_dte: int = 45
    exit_dte: int = 21
    profit_target: float = 0.50
    stop_multiple: float = 2.0
    commission: float = 0.65
    slippage: float = 0.02


def finite_float(row: dict, field: str, line: int) -> float:
    try:
        value = float(row[field])
    except (ValueError, TypeError) as exc:
        raise ValueError(f"line {line}: invalid {field}") from exc
    if not math.isfinite(value):
        raise ValueError(f"line {line}: {field} must be finite")
    return value


def load_quotes(path: Path) -> Dict[date, List[Quote]]:
    grouped: Dict[date, List[Quote]] = {}
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED - set(reader.fieldnames or [])
        if missing:
            raise ValueError("missing columns: " + ", ".join(sorted(missing)))
        for line, row in enumerate(reader, 2):
            if row["option_type"].strip().lower() != "put":
                continue
            try:
                day = date.fromisoformat(row["date"])
                expiry = date.fromisoformat(row["expiry"])
            except ValueError as exc:
                raise ValueError(f"line {line}: invalid date or expiry") from exc
            values = {name: finite_float(row, name, line) for name in
                      ("underlying_close", "sma200", "strike", "bid", "ask", "delta", "iv")}
            if expiry <= day or values["ask"] < values["bid"] or values["bid"] < 0:
                raise ValueError(f"line {line}: invalid expiry or bid/ask")
            if not (-1 <= values["delta"] <= 0) or values["iv"] <= 0:
                raise ValueError(f"line {line}: invalid put delta or iv")
            quote = Quote(day, expiry, row["underlying"].strip(),
                          values["underlying_close"], values["sma200"], values["strike"],
                          values["bid"], values["ask"], values["delta"], values["iv"])
            grouped.setdefault(day, []).append(quote)
    if not grouped:
        raise ValueError("no put quotes found")
    return grouped


def iv_rank(current: float, history: Sequence[float]) -> Optional[float]:
    if len(history) < 20:
        return None
    low, high = min(history), max(history)
    if high == low:
        return 50.0
    return min(100.0, max(0.0, 100 * (current - low) / (high - low)))


def atm_iv(quotes: Sequence[Quote]) -> float:
    return min(quotes, key=lambda q: abs(q.strike - q.spot)).iv


def pair_for_position(quotes: Sequence[Quote], pos: Position) -> Optional[Tuple[Quote, Quote]]:
    same = [q for q in quotes if q.expiry == pos.expiry]
    short = next((q for q in same if q.strike == pos.short_strike), None)
    long = next((q for q in same if q.strike == pos.long_strike), None)
    return (short, long) if short and long else None


def choose_spread(quotes: Sequence[Quote], cfg: Config) -> Optional[Tuple[Quote, Quote]]:
    expiries = sorted({q.expiry for q in quotes
                       if cfg.min_dte <= (q.expiry - q.day).days <= cfg.max_dte},
                      key=lambda expiry: abs((expiry - quotes[0].day).days - cfg.target_dte))
    if not expiries:
        return None
    chain = [q for q in quotes if q.expiry == expiries[0] and q.bid > 0]
    if len(chain) < 2:
        return None
    short = min(chain, key=lambda q: abs(q.delta + cfg.short_delta))
    longs = [q for q in chain if q.strike < short.strike]
    if not longs:
        return None
    long = min(longs, key=lambda q: abs((short.strike - q.strike) - cfg.spread_width))
    return short, long


def open_credit(short: Quote, long: Quote, cfg: Config) -> float:
    return (short.mid - cfg.slippage) - (long.mid + cfg.slippage)


def close_debit(short: Quote, long: Quote, cfg: Config) -> float:
    return (short.mid + cfg.slippage) - max(0.0, long.mid - cfg.slippage)


def backtest(grouped: Dict[date, List[Quote]], cfg: Config) -> Tuple[dict, List[dict]]:
    cash = cfg.initial_cash
    position: Optional[Position] = None
    history: deque = deque(maxlen=252)
    trades: List[dict] = []
    equity_curve: List[float] = []

    for day in sorted(grouped):
        quotes = grouped[day]
        closed_today = False
        symbols = {q.underlying for q in quotes}
        if len(symbols) != 1:
            raise ValueError(f"{day}: expected exactly one underlying")
        current_iv = atm_iv(quotes)
        rank = iv_rank(current_iv, list(history))

        if position:
            pair = pair_for_position(quotes, position)
            if pair:
                short, long = pair
                debit = max(0.0, close_debit(short, long, cfg))
                dte = (position.expiry - day).days
                reason = None
                if debit <= position.credit * (1 - cfg.profit_target):
                    reason = "profit_target"
                elif debit >= position.credit * cfg.stop_multiple:
                    reason = "stop_loss"
                elif dte <= cfg.exit_dte:
                    reason = "dte_exit"
                if reason:
                    exit_fees = cfg.commission * 2 * position.contracts
                    pnl = ((position.credit - debit) * 100 * position.contracts
                           - position.entry_fees - exit_fees)
                    cash += pnl
                    trades.append({"opened": position.opened.isoformat(), "closed": day.isoformat(),
                                   "expiry": position.expiry.isoformat(), "short_strike": position.short_strike,
                                   "long_strike": position.long_strike, "contracts": position.contracts,
                                   "credit": round(position.credit, 4), "debit": round(debit, 4),
                                   "pnl": round(pnl, 2), "reason": reason})
                    position = None
                    closed_today = True

        if position is None and not closed_today and rank is not None and rank >= cfg.min_iv_rank:
            representative = quotes[0]
            if representative.spot > representative.sma200:
                pair = choose_spread(quotes, cfg)
                if pair:
                    short, long = pair
                    credit = open_credit(short, long, cfg)
                    max_loss = (short.strike - long.strike - credit) * 100
                    risk_budget = max(0.0, cash) * cfg.risk_per_trade
                    contracts = math.floor(risk_budget / max_loss) if max_loss > 0 and credit > 0 else 0
                    if contracts >= 1:
                        fees = cfg.commission * 2 * contracts
                        position = Position(day, short.expiry, short.strike, long.strike,
                                            contracts, credit, fees)

        unrealized = 0.0
        if position:
            pair = pair_for_position(quotes, position)
            if pair:
                debit = max(0.0, close_debit(*pair, cfg))
                unrealized = ((position.credit - debit) * 100 * position.contracts
                              - position.entry_fees)
        equity_curve.append(cash + unrealized)
        history.append(current_iv)

    peak = cfg.initial_cash
    max_drawdown = 0.0
    for equity in equity_curve:
        peak = max(peak, equity)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - equity) / peak)
    ending = equity_curve[-1]
    summary = {"initial_cash": round(cfg.initial_cash, 2), "ending_equity": round(ending, 2),
               "total_return": round(ending / cfg.initial_cash - 1, 6),
               "max_drawdown": round(max_drawdown, 6), "closed_trades": len(trades),
               "open_position": position is not None}
    return summary, trades


def write_trades(path: Path, trades: Iterable[dict]) -> None:
    fields = ["opened", "closed", "expiry", "short_strike", "long_strike", "contracts",
              "credit", "debit", "pnl", "reason"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(trades)


def positive(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a positive finite number")
    return number


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("trades.csv"))
    parser.add_argument("--initial-cash", type=positive, default=100000)
    parser.add_argument("--risk-per-trade", type=positive, default=0.01)
    parser.add_argument("--min-iv-rank", type=float, default=50)
    parser.add_argument("--short-delta", type=positive, default=0.25)
    parser.add_argument("--spread-width", type=positive, default=5)
    parser.add_argument("--commission", type=float, default=0.65)
    parser.add_argument("--slippage", type=float, default=0.02)
    args = parser.parse_args()
    if not 0 < args.risk_per_trade <= 0.05:
        parser.error("--risk-per-trade must be > 0 and <= 0.05")
    if not 0 <= args.min_iv_rank <= 100 or not 0 < args.short_delta < 1:
        parser.error("IV rank must be 0..100 and delta must be 0..1")
    if args.commission < 0 or args.slippage < 0:
        parser.error("commission and slippage cannot be negative")
    return args


def main() -> int:
    args = parse_args()
    cfg = Config(initial_cash=args.initial_cash, risk_per_trade=args.risk_per_trade,
                 min_iv_rank=args.min_iv_rank, short_delta=args.short_delta,
                 spread_width=args.spread_width, commission=args.commission,
                 slippage=args.slippage)
    try:
        summary, trades = backtest(load_quotes(args.input), cfg)
        write_trades(args.output, trades)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=__import__("sys").stderr)
        return 2
    for key, value in summary.items():
        print(f"{key}: {value}")
    print(f"trades_file: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
