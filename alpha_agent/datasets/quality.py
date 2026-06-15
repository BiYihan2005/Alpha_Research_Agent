"""Data quality checks for normalized panels."""

from __future__ import annotations

import pandas as pd


def check_panel_quality(data: pd.DataFrame, required_fields: list[str] | None = None) -> dict:
    """Return basic panel quality diagnostics."""
    required = required_fields or ["open", "high", "low", "close", "volume"]
    missing = [field for field in required if field not in data.columns]
    duplicate_index = int(data.index.duplicated().sum()) if isinstance(data.index, pd.MultiIndex) else None
    return {
        "rows": int(len(data)),
        "missing_required_fields": missing,
        "duplicate_index": duplicate_index,
        "null_ratio": {col: float(data[col].isna().mean()) for col in data.columns if col in required},
        "ok": not missing and (duplicate_index in (0, None)),
    }
