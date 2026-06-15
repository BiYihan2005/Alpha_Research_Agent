"""IC and RankIC metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd


def daily_ic(factor: pd.Series, future_return: pd.Series, method: str = "pearson") -> pd.Series:
    """Compute daily cross-sectional correlation."""
    aligned = pd.concat({"factor": factor, "ret": future_return}, axis=1).replace([np.inf, -np.inf], np.nan).dropna()
    if aligned.empty:
        return pd.Series(dtype=float)

    def corr(group: pd.DataFrame) -> float:
        if group["factor"].nunique() < 2 or group["ret"].nunique() < 2:
            return np.nan
        return float(group["factor"].corr(group["ret"], method=method))

    return aligned.groupby(level="date").apply(corr).dropna()


def summarize_ic(values: pd.Series) -> dict:
    """Summarize an IC time series."""
    if values.empty:
        return {"mean": np.nan, "std": np.nan, "icir": np.nan}
    std = values.std(ddof=1)
    return {"mean": float(values.mean()), "std": float(std), "icir": float(values.mean() / std) if std else np.nan}
