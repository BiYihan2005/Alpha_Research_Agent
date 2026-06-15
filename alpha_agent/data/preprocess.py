"""Small data cleaning helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd


def clean_series(series: pd.Series) -> pd.Series:
    """Replace infinities with NaN while preserving index/name."""
    return series.replace([np.inf, -np.inf], np.nan)
