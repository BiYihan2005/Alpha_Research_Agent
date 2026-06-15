"""Dataset provider base types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd


@dataclass(frozen=True)
class FieldMetadata:
    """Metadata describing a local or external dataset field."""

    field: str
    description: str
    type: str
    frequency: str
    source: str
    region: str
    asset_class: str
    coverage: str
    requires_api_key: bool
    point_in_time_safe: bool
    local_column: str


class DataProvider(ABC):
    """Abstract interface for all data providers."""

    name: str
    requires_api_key: bool

    @abstractmethod
    def list_fields(self) -> list[FieldMetadata]:
        """Return available field metadata."""

    @abstractmethod
    def load_panel(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        universe: Iterable[str] | None = None,
        fields: Iterable[str] | None = None,
    ) -> pd.DataFrame:
        """Load a normalized MultiIndex(date, asset) panel."""

    @abstractmethod
    def normalize(self, raw: pd.DataFrame | Path | str) -> pd.DataFrame:
        """Normalize raw provider output to the project panel format."""
