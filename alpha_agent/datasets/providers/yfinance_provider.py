"""Optional yfinance provider."""

from __future__ import annotations

from typing import Iterable

import pandas as pd

from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.datasets.base import DataProvider, FieldMetadata
from alpha_agent.datasets.field_registry import default_ohlcv_fields
from alpha_agent.datasets.providers.sample_provider import _filter_panel


class YFinanceProvider(DataProvider):
    """Download public Yahoo Finance daily OHLCV data when yfinance is installed."""

    name = "yfinance"
    requires_api_key = False

    def list_fields(self) -> list[FieldMetadata]:
        return default_ohlcv_fields(self.name, region="US")

    def load_panel(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        universe: Iterable[str] | None = None,
        fields: Iterable[str] | None = None,
    ) -> pd.DataFrame:
        try:
            import yfinance as yf
        except ImportError as exc:
            raise RuntimeError("yfinance is optional. Install with pip install -e '.[yfinance]' to use this provider.") from exc
        tickers = list(universe or ["AAPL", "MSFT", "NVDA"])
        raw = yf.download(tickers, start=start_date, end=end_date, group_by="ticker", auto_adjust=False, progress=False)
        data = self.normalize_download(raw, tickers)
        return _filter_panel(data, start_date, end_date, tickers, fields)

    def normalize(self, raw: pd.DataFrame) -> pd.DataFrame:
        return load_ohlcv_csv(raw)

    def normalize_download(self, raw: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
        rows = []
        if isinstance(raw.columns, pd.MultiIndex):
            for ticker in tickers:
                if ticker not in raw.columns.get_level_values(0):
                    continue
                frame = raw[ticker].reset_index()
                rows.extend(_yfinance_rows(frame, ticker))
        else:
            rows.extend(_yfinance_rows(raw.reset_index(), tickers[0]))
        return load_ohlcv_csv(pd.DataFrame(rows))


def _yfinance_rows(frame: pd.DataFrame, ticker: str) -> list[dict]:
    rows = []
    for _, row in frame.iterrows():
        rows.append(
            {
                "date": row["Date"],
                "asset": ticker,
                "open": row.get("Open"),
                "high": row.get("High"),
                "low": row.get("Low"),
                "close": row.get("Close"),
                "volume": row.get("Volume"),
                "amount": row.get("Volume", 0) * row.get("Close", 0),
                "vwap": row.get("Close"),
                "industry": "Unknown",
                "market_cap": None,
            }
        )
    return rows
