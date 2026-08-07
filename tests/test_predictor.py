from __future__ import annotations

import csv
import json
import math
import tempfile
import threading
import unittest
from datetime import date, timedelta
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from taifex_predictor.__main__ import main
from taifex_predictor.analysis import analyze
from taifex_predictor.backtest import BacktestConfig, _feature_names, _fit, _signal, build_features, make_examples, run_backtest
from taifex_predictor.data import EXTENDED_FIELDS, MarketRow, feature_profile, load_csv
from taifex_predictor.demo_data import generate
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
        self.assertEqual(result["predictions"], 29)
        self.assertEqual(result["correct"] / result["predictions"], result["accuracy"])
        self.assertEqual(result["first_prediction_date"], "2024-02-10")
        self.assertEqual(result["last_prediction_date"], "2024-03-09")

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
            with self.assertRaisesRegex(ValueError, "第 3 行欄位 date 重複日期"):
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
            self.assertEqual(main([str(csv_path), "--min-train", "20", "--confidence-threshold", "1"]), 2)
            self.assertEqual(main([str(Path(directory) / "missing.csv")]), 1)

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
            self.assertEqual(report["predictions"], 29)

            bad = Request(base + "/analyze", b"{}", {"Content-Type": "application/json"})
            with self.assertRaises(HTTPError) as caught:
                urlopen(bad, timeout=3)
            self.assertEqual(caught.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_extended_csv_and_demo_generator(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "extended.csv"
            generate(path, 45)
            rows = load_csv(path)
            self.assertEqual(feature_profile(rows), "extended")
            self.assertTrue(all(getattr(rows[0], field) is not None for field in EXTENDED_FIELDS))

    def test_partial_extended_header_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            path.write_text("date,futures_close,index_close,taiwan_vix\n2024-01-01,1,1,20\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "extended 欄位不完整"):
                load_csv(path)

    def test_missing_baseline_field_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            path.write_text("date,index_close\n2024-01-01,1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "第 1 行.*futures_close"):
                load_csv(path)

    def test_invalid_numeric_values_name_line_and_field(self) -> None:
        for value, message in (("NaN", "有限數"), ("Infinity", "有限數"), ("-1", "大於零"), ("no", "數字")):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "bad.csv"
                path.write_text(f"date,futures_close,index_close\n2024-01-01,{value},1\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, rf"第 2 行欄位 futures_close.*{message}"):
                    load_csv(path)

    def test_rolling_features_do_not_read_future(self) -> None:
        rows = self.make_rows(50)
        before = build_features(rows, 30)
        changed = rows[:]
        changed[40] = MarketRow(changed[40].date, changed[40].futures_close * 9, changed[40].index_close * 9)
        self.assertEqual(before, build_features(changed, 30))

    def test_standardization_uses_training_rows_only(self) -> None:
        examples, _ = make_examples(self.make_rows(55))
        names = _feature_names(examples[0], 5, 5)
        _, means, _ = _fit(examples[:20], names, .01)
        altered = examples[:20] + [examples[-1]]
        _, same_means, _ = _fit(altered[:20], names, .01)
        self.assertEqual(means, same_means)

    def test_future_change_does_not_change_earlier_predictions(self) -> None:
        rows = self.make_rows(75)
        config = BacktestConfig(min_train=20, tune_every=100)
        original = run_backtest(rows, config=config)["prediction_records"]
        changed = rows[:]
        changed[-2] = MarketRow(changed[-2].date, changed[-2].futures_close * 2, changed[-2].index_close * 2)
        revised = run_backtest(changed, config=config)["prediction_records"]
        cutoff = changed[-2].date.isoformat()
        old = [(p["prediction_date"], p["probability_up"], p["signal"]) for p in original if p["prediction_date"] < cutoff]
        new = [(p["prediction_date"], p["probability_up"], p["signal"]) for p in revised if p["prediction_date"] < cutoff]
        self.assertEqual(old, new)

    def test_signal_threshold_boundaries(self) -> None:
        self.assertEqual(_signal(.60, .60), "看漲")
        self.assertEqual(_signal(.40, .60), "看跌")
        self.assertEqual(_signal(.50, .60), "訊號不明")

    def test_extended_night_return_belongs_to_same_prediction_date(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "extended.csv"
            generate(path, 40)
            rows = load_csv(path)
            features = build_features(rows, 20)
            self.assertEqual(features["tx_night_return"], rows[20].tx_night_return)

    def test_web_rejects_request_over_two_megabytes(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        try:
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            connection.putrequest("POST", "/analyze")
            connection.putheader("Content-Length", str(2 * 1024 * 1024 + 1))
            connection.endheaders()
            self.assertEqual(connection.getresponse().status, 400)
            connection.close()
        finally:
            server.shutdown(); server.server_close(); thread.join(timeout=3)

    def test_report_metrics_are_internally_consistent(self) -> None:
        report = run_backtest(self.make_rows(75), config=BacktestConfig(min_train=20, confidence_threshold=.99, min_effective_predictions=1))
        self.assertEqual(report["bullish_predictions"] + report["bearish_predictions"] + report["no_signal_count"], report["predictions"])
        self.assertAlmostEqual(report["coverage"], (report["bullish_predictions"] + report["bearish_predictions"]) / report["predictions"])
        self.assertEqual(sum(report["confusion_matrix"].values()), report["predictions"])


if __name__ == "__main__":
    unittest.main()
