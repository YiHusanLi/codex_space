import csv
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from strategy import Config, backtest, iv_rank, load_quotes


FIELDS = ["date", "expiry", "underlying", "underlying_close", "sma200", "strike",
          "option_type", "bid", "ask", "delta", "iv"]


class StrategyTests(unittest.TestCase):
    def test_iv_rank_requires_history_and_handles_flat_range(self):
        self.assertIsNone(iv_rank(0.2, [0.2] * 19))
        self.assertEqual(iv_rank(0.2, [0.2] * 20), 50.0)
        self.assertEqual(iv_rank(0.3, [0.1, 0.3] * 10), 100.0)

    def test_load_rejects_crossed_market(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            with path.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerow(dict(zip(FIELDS, ["2026-01-01", "2026-02-15", "SPY", 500,
                                                    490, 490, "put", 2, 1, -0.25, 0.2])))
            with self.assertRaisesRegex(ValueError, "bid/ask"):
                load_quotes(path)

    def test_backtest_opens_and_closes_at_profit_target(self):
        grouped = {}
        start = date(2026, 1, 1)
        for offset in range(22):
            day = start + timedelta(days=offset)
            expiry = start + timedelta(days=60)
            iv = 0.10 + offset * 0.01
            short_mid = 2.0 if offset < 21 else 0.5
            long_mid = 0.5 if offset < 21 else 0.1
            rows = []
            for strike, delta, mid in [(495, -0.25, short_mid), (490, -0.15, long_mid)]:
                from strategy import Quote
                rows.append(Quote(day, expiry, "SPY", 510, 500, strike,
                                  max(0, mid - 0.05), mid + 0.05, delta, iv))
            grouped[day] = rows
        summary, trades = backtest(grouped, Config(min_iv_rank=50, slippage=0))
        self.assertEqual(summary["closed_trades"], 1)
        self.assertEqual(trades[0]["reason"], "profit_target")
        self.assertGreater(trades[0]["pnl"], 0)


if __name__ == "__main__":
    unittest.main()
