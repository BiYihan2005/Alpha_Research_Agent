"""Top bucket turnover metric."""

from __future__ import annotations

import numpy as np
import pandas as pd


def top_group_turnover(factor: pd.Series, group_num: int = 5) -> float:
    """Approximate turnover as one minus top-group overlap between dates."""
    values = factor.replace([np.inf, -np.inf], np.nan).dropna()
    top_sets: list[set] = []
    for _, group in values.groupby(level="date"):
        if len(group) < group_num:
            continue
        cutoff = group.quantile(1 - 1 / group_num)
        top_sets.append(set(group[group >= cutoff].index.get_level_values("asset")))
    turnovers = []
    for prev, curr in zip(top_sets, top_sets[1:]):
        denom = max(len(curr), 1)
        turnovers.append(1 - len(prev & curr) / denom)
    return float(np.mean(turnovers)) if turnovers else np.nan
