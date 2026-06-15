"""Grouped forward-return metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


def group_return_stats(factor: pd.Series, future_return: pd.Series, group_num: int = 5) -> dict:
    """Calculate quantile group returns, spread, and monotonicity."""
    df = pd.concat({"factor": factor, "ret": future_return}, axis=1).replace([np.inf, -np.inf], np.nan).dropna()
    if df.empty:
        return {"group_returns": {}, "spread": np.nan, "monotonicity": np.nan}

    def assign(group: pd.DataFrame) -> pd.DataFrame:
        group = group.copy()
        try:
            group["bucket"] = pd.qcut(group["factor"], group_num, labels=False, duplicates="drop") + 1
        except ValueError:
            group["bucket"] = np.nan
        return group

    bucketed = df.groupby(level="date", group_keys=False).apply(assign).dropna(subset=["bucket"])
    if bucketed.empty:
        return {"group_returns": {}, "spread": np.nan, "monotonicity": np.nan}
    group_means = bucketed.groupby("bucket")["ret"].mean().to_dict()
    spread = group_means.get(float(group_num), np.nan) - group_means.get(1.0, np.nan)
    if len(group_means) >= 2:
        mono = spearmanr(list(group_means.keys()), list(group_means.values())).correlation
    else:
        mono = np.nan
    return {"group_returns": group_means, "spread": float(spread), "monotonicity": float(mono) if mono == mono else np.nan}
