from __future__ import annotations

import csv
import json
import math
import tempfile
import threading
import unittest
from datetime import date, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from taifex_predictor.__main__ import main
from taifex_predictor.analysis import analyze
from taifex_predictor.backtest import run_backtest
from taifex_predictor.data import MarketRow, load_csv
from taifex_predictor.web import DashboardHandler


class PredictorTests(unittest.TestCase):
    def make_rows(self, count: int = 70) -> list[MarketRow]:
        rows = []
        index = 10_000.0
        for day in range(count):
            index *= math.exp(0.004 if day % 3 else -0.002)
            rows.append(MarketRow(date(2024, 1, 1) + timedelta(days=day), index * 1.002, index))
        return rows

    def test_walk_forward_returns_consistent_counts(self) -> None:
        result = run_backtest(self.make_rows(), min_train=20)
        self.assertEqual(result.predictions, 44)
        self.assertEqual(result.correct / result.predictions, result.accuracy)
        self.assertEqual(result.first_prediction_date, "2024-01-27")
        self.assertEqual(result.last_prediction_date, "2024-03-10")

    def test_rejects_insufficient_data(self) -> None:
        with self.assertRaisesRegex(ValueError, "資料不足"):
            run_backtest(self.make_rows(26), min_train=20)

    def test_analysis_contains_prediction_zones_and_win_rates(self) -> None:
        report = analyze(self.make_rows(), min_train=20)
        self.assertIn(report["direction"], ("看漲", "看跌"))
        self.assertGreaterEqual(report["resistance"], report["support"])
        self.assertLess(report["support_zone"][0], report["support_zone"][1])
        self.assertGreaterEqual(report["confidence"], 0.5)
        self.assertGreaterEqual(report["recent_accuracy"], 0.0)

    def test_csv_sorts_and_rejects_duplicate_dates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "market.csv"
            path.write_text("date,futures_close,index_close\n2024-01-02,101,100\n2024-01-01,100,99\n", encoding="utf-8")
            self.assertEqual(load_csv(path)[0].date.isoformat(), "2024-01-01")
            path.write_text("date,futures_close,index_close\n2024-01-01,101,100\n2024-01-01,102,101\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "重複日期"):
                load_csv(path)

    def test_cli_writes_report_and_signals_failed_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "market.csv"
            output = Path(directory) / "report.json"
            with csv_path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["date", "futures_close", "index_close"])
                for row in self.make_rows():
                    writer.writerow([row.date, row.futures_close, row.index_close])
            code = main([str(csv_path), "--min-train", "20", "--target-accuracy", "1", "--output", str(output)])
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(code, 0 if report["passed"] else 2)
            self.assertEqual(report["target_accuracy"], 1.0)

    def test_dashboard_serves_page_and_analyzes_csv(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            with urlopen(base, timeout=3) as response:
                self.assertIn("方向分析儀", response.read().decode())
            csv_text = "date,futures_close,index_close\n" + "".join(
                f"{row.date},{row.futures_close},{row.index_close}\n" for row in self.make_rows()
            )
            body = json.dumps({"csv": csv_text, "min_train": 20}).encode()
            request = Request(base + "/analyze", body, {"Content-Type": "application/json"})
            with urlopen(request, timeout=10) as response:
                report = json.loads(response.read())
            self.assertEqual(report["predictions"], 44)

            bad = Request(base + "/analyze", b"{}", {"Content-Type": "application/json"})
            with self.assertRaises(HTTPError) as caught:
                urlopen(bad, timeout=3)
            self.assertEqual(caught.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
