"""Reproduce the bundled A-share sample from one pinned, CC BY 4.0 dataset.

Only the maintainer running this script needs DuckDB. The website, tests and
Python engine use the checked-in CSV without contacting a data provider.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import shutil
import tempfile
import urllib.request
from pathlib import Path

import duckdb

REVISION = "8468629d8ae110f602a65ee30bfdbad6f4707991"
URL = f"https://huggingface.co/datasets/zcxi/suju/resolve/{REVISION}/merged_stock.parquet?download=true"
SHA256 = "8d93f3e15d5ad5931776a5e313493103b82fe0ca74d50b116ed399530433e622"
TARGET = Path(__file__).resolve().parents[1] / "data_sample" / "cn30_daily.csv"
CODES = (
    "600000 600009 600019 600025 600028 600030 600031 600036 600048 600050 "
    "600089 600104 600111 600176 600196 600276 600309 600438 600519 600570 "
    "600585 600600 600690 600809 600887 600900 601012 601318 601398 601668"
).split()


def extract(source: Path) -> bytes:
    digest = hashlib.sha256()
    with source.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != SHA256:
        raise ValueError("The source differs from the pinned zcxi/suju Parquet file.")

    with duckdb.connect() as con:
        rows = con.execute("""
            SELECT Date::DATE, StockCode, Open, High, Low, Close, Vol, Amount
            FROM read_parquet(?)
            WHERE Date BETWEEN '2024-01-01' AND '2025-12-31'
              AND StockCode IN (SELECT unnest(?))
            ORDER BY Date, StockCode
        """, [str(source), CODES]).fetchall()
    if len(rows) != 485 * len(CODES) or len({(r[0], r[1]) for r in rows}) != len(rows):
        raise ValueError("Unexpected number of stock-days or duplicate data.")

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["date", "asset", "open", "high", "low", "close", "volume", "amount", "vwap"])
    for day, code, op, high, low, close, volume, amount in rows:
        prices = [f"{p:.2f}" for p in (op, high, low, close)]
        writer.writerow([day, f"{code}.SH", *prices, volume, f"{amount:.0f}", f"{amount / volume:.6f}"])
    return buf.getvalue().encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parquet", type=Path, help="Read a previously downloaded source file.")
    parser.add_argument("--output", type=Path, default=TARGET, help="Create a new CSV or check an existing CSV.")
    args = parser.parse_args()
    if args.parquet:
        content = extract(args.parquet)
    else:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "merged_stock.parquet"
            with urllib.request.urlopen(URL, timeout=120) as response, source.open("wb") as out:
                shutil.copyfileobj(response, out)
            content = extract(source)
    if args.output.exists():
        if args.output.read_bytes() != content:
            raise SystemExit(f"Content differs. Refusing to overwrite {args.output}.")
    else:
        args.output.write_bytes(content)
    print(hashlib.sha256(content).hexdigest(), args.output)


if __name__ == "__main__":
    main()
