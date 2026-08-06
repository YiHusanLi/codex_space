#!/usr/bin/env python3
"""Generate deterministic synthetic quotes for an end-to-end CLI demonstration."""

import argparse
import csv
from datetime import date, timedelta
from pathlib import Path


FIELDS = [
    "date", "expiry", "underlying", "underlying_close", "sma200", "strike",
    "option_type", "bid", "ask", "delta", "iv",
]


def write_demo(path: Path) -> None:
    start = date(2026, 1, 1)
    expiry = start + timedelta(days=60)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for offset in range(22):
            day = start + timedelta(days=offset)
            iv = 0.10 + offset * 0.01
            short_mid = 2.0 if offset < 21 else 0.5
            long_mid = 0.5 if offset < 21 else 0.1
            for strike, delta, mid in (
                (495, -0.25, short_mid),
                (490, -0.15, long_mid),
            ):
                writer.writerow({
                    "date": day.isoformat(),
                    "expiry": expiry.isoformat(),
                    "underlying": "SPY",
                    "underlying_close": 510,
                    "sma200": 500,
                    "strike": strike,
                    "option_type": "put",
                    "bid": max(0, mid - 0.05),
                    "ask": mid + 0.05,
                    "delta": delta,
                    "iv": round(iv, 4),
                })


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        write_demo(args.output)
    except OSError as exc:
        parser.error(str(exc))
    print(f"demo_file: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
