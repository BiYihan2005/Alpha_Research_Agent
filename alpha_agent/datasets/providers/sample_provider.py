"""Synthetic sample data provider."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.sample_generator import generate_sample_data
from alpha_agent.datasets.base import DataProvider, FieldMetadata
from alpha_agent.datasets.field_registry import default_ohlcv_fields


class SampleProvider(DataProvider):
    """Provider backed by deterministic generated OHLCV data."""

    name = "sample"
    requires_api_key = False

    def __init__(self, path: str | Path = "data_sample/ohlcv_sample.csv") -> None:
        self.path = Path(path)

    def list_fields(self) -> list[FieldMetadata]:
        return default_ohlcv_fields(self.name)

    def load_panel(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        universe: Iterable[str] | None = None,
        fields: Iterable[str] | None = None,
    ) -> pd.DataFrame:
        if not self.path.exists():
            generate_sample_data(self.path)
        data = load_ohlcv_csv(self.path)
        return _filter_panel(data, start_date, end_date, universe, fields)

    def normalize(self, raw: pd.DataFrame | Path | str) -> pd.DataFrame:
        return load_ohlcv_csv(raw)


def _filter_panel(
    data: pd.DataFrame,
    start_date: str | None,
    end_date: str | None,
    universe: Iterable[str] | None,
    fields: Iterable[str] | None,
) -> pd.DataFrame:
    result = data
    if start_date:
        result = result[result.index.get_level_values("date") >= pd.Timestamp(start_date)]
    if end_date:
        result = result[result.index.get_level_values("date") <= pd.Timestamp(end_date)]
    if universe:
        result = result[result.index.get_level_values("asset").isin(list(universe))]
    if fields:
        keep = [field for field in fields if field in result.columns]
        derived = [field for field in ["return", "ret_fwd_1d", "ret_fwd_5d", "ret_fwd_10d"] if field in result.columns]
        result = result[list(dict.fromkeys(keep + derived))]
    return result
