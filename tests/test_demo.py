import tempfile
import unittest
from pathlib import Path

from examples.generate_demo_data import write_demo
from strategy import Config, backtest, load_quotes


class DemoTests(unittest.TestCase):
    def test_generated_demo_runs_end_to_end(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demo.csv"
            write_demo(path)
            summary, trades = backtest(load_quotes(path), Config())
            self.assertEqual(summary["closed_trades"], 1)
            self.assertFalse(summary["open_position"])
            self.assertEqual(trades[0]["reason"], "profit_target")


if __name__ == "__main__":
    unittest.main()
