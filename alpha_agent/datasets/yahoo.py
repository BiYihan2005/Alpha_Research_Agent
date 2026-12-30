"""Optional download through yfinance. Personal research use only; see Yahoo's terms."""

from __future__ import annotations

import pandas as pd


def to_long(raw: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    """yfinance's wide layout to one row per date and asset. Missing symbols are an error."""
    if not isinstance(raw.columns, pd.MultiIndex):
        raw = pd.concat({tickers[0]: raw}, axis=1)
    missing = [t for t in tickers if t not in raw.columns.get_level_values(0) or raw[t].dropna(how="all").empty]
    if missing:
        raise RuntimeError(f"没有下载到：{'、'.join(missing)}。请检查代码、日期和网络。")
    frames = []
    for ticker in tickers:
        frame = raw[ticker].dropna(how="all").rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
        frames.append(frame.assign(date=frame.index, asset=ticker, vwap=frame[["high", "low", "close"]].mean(axis=1)))
    return pd.concat(frames, ignore_index=True)


def download(tickers: list[str], start: str, end: str | None = None) -> pd.DataFrame:
    try:
        import yfinance
    except ImportError as exc:
        raise RuntimeError("下载行情需要 yfinance：pip install -e '.[yfinance]'") from exc
    # Adjusted prices: otherwise a split looks like a 50% loss.
    raw = yfinance.download(tickers, start=start, end=end, group_by="ticker", auto_adjust=True, progress=False)
    return to_long(raw, tickers)
