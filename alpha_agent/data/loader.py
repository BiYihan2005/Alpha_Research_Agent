"""Load long-format OHLCV data into a factor-ready panel."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {"date", "asset", "open", "high", "low", "close", "volume"}


def load_ohlcv_csv(path: str | Path | pd.DataFrame, date_col: str = "date", asset_col: str = "asset") -> pd.DataFrame:
    """Load sample CSV or DataFrame, standardize index, and add returns."""
    df = path.copy() if isinstance(path, pd.DataFrame) else pd.read_csv(path)
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    if date_col != "date":
        df = df.rename(columns={date_col: "date"})
    if asset_col != "asset":
        df = df.rename(columns={asset_col: "asset"})
    df["date"] = pd.to_datetime(df["date"])
    for col in ["open", "high", "low", "close", "volume", "amount", "vwap", "market_cap"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "vwap" not in df:
        df["vwap"] = df[["open", "high", "low", "close"]].mean(axis=1)
    if "amount" not in df:
        df["amount"] = df["volume"] * df["vwap"]
    df = df.sort_values(["asset", "date"])
    grouped = df.groupby("asset", group_keys=False)
    df["return"] = grouped["close"].pct_change()
    for days in [1, 5, 10]:
        df[f"ret_fwd_{days}d"] = grouped["close"].shift(-days) / df["close"] - 1
    df = df.replace([np.inf, -np.inf], np.nan)
    return df.set_index(["date", "asset"]).sort_index()
