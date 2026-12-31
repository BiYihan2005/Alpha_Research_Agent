"""Cross-sectional regressions: neutralisation and Fama-MacBeth."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from alpha_agent.evaluation import metrics as m

NEUTRAL = {"industry": ("行业", "industry"), "size": ("市值", "market_cap")}  # key: (label, column)
SPARE = 10  # Observations a day needs beyond the number of estimated coefficients.


def exposures(panel: pd.DataFrame) -> dict[str, np.ndarray]:
    """Industry codes (-1 when unknown) and log market value, for the columns the data has."""
    found = {}
    if "industry" in panel and panel["industry"].notna().any():
        found["industry"] = pd.Series(pd.factorize(panel["industry"])[0], index=panel.index).unstack("asset").to_numpy()
    if "market_cap" in panel and (panel["market_cap"] > 0).any():
        value = panel["market_cap"].where(panel["market_cap"] > 0)
        found["size"] = np.log(value).unstack("asset").to_numpy(float)
    return found


def within(values: np.ndarray, groups: np.ndarray | None) -> tuple[np.ndarray, int]:
    """Columns minus their group mean, and how many means were taken. Same result as adding dummies."""
    if groups is None:
        return values - values.mean(axis=0), 1
    _, codes = np.unique(groups, return_inverse=True)
    count = np.bincount(codes)
    means = np.column_stack([np.bincount(codes, weights=column) / count for column in values.T])
    return values - means[codes], len(count)


def neutralise(factor: np.ndarray, known: dict[str, np.ndarray], kinds: tuple[str, ...]) -> np.ndarray:
    """Residual of the factor's daily ranks after industry means and log market value.

    Uses same-day values only. A share that is alone in its industry has no peers, so its residual is zero.
    """
    ranks = m.rank_rows(factor)
    size, industry = known["size"] if "size" in kinds else None, known["industry"] if "industry" in kinds else None
    out = np.full_like(ranks, np.nan)
    for t in range(len(ranks)):
        ok = np.isfinite(ranks[t])
        if size is not None:
            ok &= np.isfinite(size[t])
        if industry is not None:
            ok &= industry[t] >= 0
        columns = [ranks[t, ok]] + ([size[t, ok]] if size is not None else [])
        if ok.sum() <= SPARE:
            continue
        clean, used = within(np.column_stack(columns), None if industry is None else industry[t, ok])
        if ok.sum() - used - len(columns) + 1 < SPARE:
            continue
        rest = clean[:, 0]
        if size is not None and clean[:, 1] @ clean[:, 1] > 1e-12:
            rest = rest - clean[:, 1] * (clean[:, 1] @ rest) / (clean[:, 1] @ clean[:, 1])
        out[t, ok] = rest
    return out


def standard(values: np.ndarray) -> np.ndarray:
    """Clip a day's values at the 1st and 99th percentiles, then scale to mean 0 and deviation 1."""
    values = np.clip(values, *np.quantile(values, [0.01, 0.99]))
    spread = values.std()
    return (values - values.mean()) / spread if spread > 1e-12 else np.zeros_like(values)


def fama_macbeth(label: np.ndarray, columns: dict[str, np.ndarray], lag: int, industry: np.ndarray | None = None) -> dict | None:
    """Regress forward returns on the columns every day, then test the average coefficients.

    Coefficients are the return over the forecast window for one standard deviation of the variable.
    Neighbouring windows overlap, so the t-statistics use Newey-West with ``lag``. p is two-sided.
    """
    names = list(columns)
    slopes, fits, sizes = np.full((len(label), len(names)), np.nan), [], []
    for t in range(len(label)):
        ok = np.isfinite(label[t]) & np.all([np.isfinite(c[t]) for c in columns.values()], axis=0)
        if industry is not None:
            ok &= industry[t] >= 0
        n = int(ok.sum())
        if n <= len(names) + SPARE:
            continue
        design = np.column_stack([standard(c[t, ok]) for c in columns.values()])
        clean, used = within(np.column_stack([label[t, ok], design]), None if industry is None else industry[t, ok])
        if n - used - len(names) < SPARE:
            continue
        y, x = clean[:, 0], clean[:, 1:]
        beta, _, rank, _ = np.linalg.lstsq(x, y, rcond=1e-8)
        if rank < len(names):  # Two columns say the same thing that day, so no unique answer.
            continue
        rest, total = y - x @ beta, label[t, ok] - label[t, ok].mean()
        slopes[t] = beta
        fits.append(1 - (rest @ rest) / (total @ total) if total @ total > 0 else math.nan)
        sizes.append(n)
    if len(sizes) < max(10, 2 * lag):
        return None
    rows = []
    for name, series in zip(names, slopes.T):
        t = m.newey_west_t(series, lag)
        rows.append({"name": name, "coefficient": float(np.nanmean(series)), "t": t, "p": 2 * m.upper_tail(abs(t))})
    return {"rows": rows, "days": len(sizes), "assets": int(np.median(sizes)), "r2": float(np.nanmean(fits)), "industry": industry is not None}
