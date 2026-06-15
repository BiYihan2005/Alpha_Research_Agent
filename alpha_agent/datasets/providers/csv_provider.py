"""User CSV provider."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.datasets.base import DataProvider, FieldMetadata
from alpha_agent.datasets.field_registry import default_ohlcv_fields
from alpha_agent.datasets.providers.sample_provider import _filter_panel


class CSVProvider(DataProvider):
    """Provider for user-supplied long-format OHLCV CSV files."""

    name = "csv"
    requires_api_key = False

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def list_fields(self) -> list[FieldMetadata]:
        return default_ohlcv_fields(self.name, region="user")

    def load_panel(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        universe: Iterable[str] | None = None,
        fields: Iterable[str] | None = None,
    ) -> pd.DataFrame:
        data = load_ohlcv_csv(self.path)
        return _filter_panel(data, start_date, end_date, universe, fields)

    def normalize(self, raw: pd.DataFrame | Path | str) -> pd.DataFrame:
        return load_ohlcv_csv(raw)
