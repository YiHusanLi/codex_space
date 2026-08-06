from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .backtest import run_backtest
from .data import load_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="台指期預測臺灣加權次日方向的 walk-forward 回測")
    parser.add_argument("csv", help="包含 date,futures_close,index_close 的 CSV")
    parser.add_argument("--min-train", type=int, default=120, help="首次預測前的最少訓練樣本")
    parser.add_argument("--target-accuracy", type=float, default=0.90, help="驗收準確率門檻 (0~1)")
    parser.add_argument("--output", help="選擇性 JSON 報告輸出路徑")
    args = parser.parse_args(argv)
    if not 0.0 < args.target_accuracy <= 1.0:
        parser.error("--target-accuracy 必須大於 0 且小於或等於 1")

    try:
        result = run_backtest(load_csv(args.csv), args.min_train)
        report = asdict(result)
        report.update({"target_accuracy": args.target_accuracy, "passed": result.accuracy >= args.target_accuracy})
        rendered = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        print(rendered)
        return 0 if report["passed"] else 2
    except (ValueError, OSError) as exc:
        print(f"錯誤: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
