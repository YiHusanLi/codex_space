from __future__ import annotations
import argparse, csv, math, random
from datetime import date, timedelta
from pathlib import Path
from .data import BASE_FIELDS, EXTENDED_FIELDS


def generate(path: str | Path, count: int = 400, seed: int = 20260807) -> None:
    if count < 30: raise ValueError("count 必須至少為 30")
    rng = random.Random(seed); index = 18000.; oi = 80000.; current = date(2022, 1, 3); rows=[]
    for i in range(count):
        while current.weekday() >= 5: current += timedelta(days=1)
        night = rng.gauss(0, .006); day_return = .25*night + rng.gauss(0, .008)
        futures=index*(1+rng.gauss(0,.002)); oi=max(1000,oi+rng.gauss(0,1200))
        rows.append([current, futures, index, max(1000,70000+rng.gauss(0,9000)),oi,rng.gauss(-5000,7000),max(0,.95+rng.gauss(0,.12)),max(0,1.05+rng.gauss(0,.1)),max(1,20+rng.gauss(0,3)),rng.gauss(0,15000),night])
        index *= math.exp(day_return)
        current += timedelta(days=1)
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer=csv.writer(stream); writer.writerow(BASE_FIELDS+EXTENDED_FIELDS); writer.writerows(rows)


def main(argv: list[str] | None = None) -> None:
    parser=argparse.ArgumentParser(description="產生可重現、不可代表市場績效的 extended 示範資料")
    parser.add_argument("output"); parser.add_argument("--count",type=int,default=400); parser.add_argument("--seed",type=int,default=20260807)
    args=parser.parse_args(argv); generate(args.output,args.count,args.seed)

if __name__ == "__main__": main()
