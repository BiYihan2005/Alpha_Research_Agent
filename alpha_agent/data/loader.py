"""Turn long-format daily prices into the panel every other module reads."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from alpha_agent.data.quality import DataQualityError, check_raw_prices

NUMERIC = ["open", "high", "low", "close", "volume", "amount", "vwap", "market_cap"]


def read_prices(source: str | Path | pd.DataFrame, date_col: str = "date", asset_col: str = "asset") -> pd.DataFrame:
    """Read raw rows and coerce types without judging them."""
    df = source.copy() if isinstance(source, pd.DataFrame) else pd.read_csv(source)
    df = df.rename(columns={date_col: "date", asset_col: "asset"})
    if "date" in df:
        df["date"] = pd.to_datetime(df["date"])
    if "asset" in df:
        df["asset"] = df["asset"].astype(str)
    for col in NUMERIC:
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)
    return df


def build_panel(df: pd.DataFrame) -> pd.DataFrame:
    """Align rows to one trading calendar and add same-day derived fields.

    Alignment matters: rolling windows and lags count rows. If a suspended stock
    simply had fewer rows, "five days ago" would silently mean six or more.
    No future value is stored in the panel, so no formula can reach one.
    """
    df = df.copy()
    if "vwap" not in df:
        df["vwap"] = df[["open", "high", "low", "close"]].mean(axis=1)
    if "amount" not in df:
        df["amount"] = df["volume"] * df["vwap"]
    df = df.set_index(["date", "asset"]).sort_index()
    grid = pd.MultiIndex.from_product([df.index.levels[0], df.index.levels[1]], names=["date", "asset"])
    df = df.reindex(grid)
    if "industry" in df:
        df["industry"] = df.groupby(level="asset")["industry"].transform(lambda s: s.ffill())
    df = df.astype({c: float for c in df.columns if pd.api.types.is_integer_dtype(df[c])})  # Counts, such as posts.
    previous = df.groupby(level="asset")["close"].shift(1)
    df["return"] = df["close"] / previous - 1
    return df.replace([np.inf, -np.inf], np.nan)


def load_ohlcv_csv(source: str | Path | pd.DataFrame, date_col: str = "date", asset_col: str = "asset") -> pd.DataFrame:
    """Read, check and align. Raises :class:`DataQualityError` on a failed check."""
    raw = read_prices(source, date_col, asset_col)
    checks = check_raw_prices(raw)
    if any(c["status"] == "fail" for c in checks):
        raise DataQualityError(checks)
    return build_panel(raw)


def forward_return(panel: pd.DataFrame, horizon: int, skip: int = 0) -> pd.Series:
    """Return from the next open to the open ``horizon`` days later.

    ``skip`` leaves out the first days: ``horizon=20, skip=5`` is the return of days 6 to 20.

    A signal computed from today's close cannot be traded at that same close, so
    entry is the following open.
    """
    by_asset = panel.groupby(level="asset")["open"]
    return by_asset.shift(-1 - horizon) / by_asset.shift(-1 - skip) - 1
