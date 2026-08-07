from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .analysis import analyze
from .data import load_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="08:30 台指期預測臺灣加權次日方向 walk-forward 回測")
    parser.add_argument("csv"); parser.add_argument("--min-train", type=int, default=120)
    parser.add_argument("--confidence-threshold", type=float, default=.60)
    parser.add_argument("--target-accuracy", type=float, default=.90); parser.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        report = analyze(load_csv(args.csv), args.min_train, args.target_accuracy, args.confidence_threshold)
        rendered = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output: Path(args.output).write_text(rendered+"\n", encoding="utf-8")
        print(rendered); return 0 if report["passed"] else 2
    except (ValueError, OSError) as exc:
        print(f"錯誤: {exc}", file=sys.stderr); return 1

if __name__ == "__main__": raise SystemExit(main())
