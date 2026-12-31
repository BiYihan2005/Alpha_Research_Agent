"""Cross-sectional statistics on wide (date x asset) matrices."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd


def rank_rows(values: np.ndarray) -> np.ndarray:
    """Percentile rank inside each date, average rank for ties, NaN kept.

    Values are first rounded to 12 digits of the day's largest value. Without this,
    two assets that should tie can differ by 1e-17, and their order then depends on
    the CPU and numpy build.
    """
    largest = np.where(np.isfinite(values), np.abs(values), 0.0).max(axis=1, keepdims=True)
    tidy = np.round(values / np.where(largest > 0, largest, 1.0), 12)
    return pd.DataFrame(tidy).rank(axis=1, pct=True).to_numpy()


def row_correlation(x: np.ndarray, y: np.ndarray, min_assets: int = 5) -> np.ndarray:
    """Pearson correlation per date over assets where both values exist."""
    ok = np.isfinite(x) & np.isfinite(y)
    n = ok.sum(axis=1)
    x, y = np.where(ok, x, 0.0), np.where(ok, y, 0.0)
    safe = np.maximum(n, 1)[:, None]
    x = np.where(ok, x - x.sum(axis=1, keepdims=True) / safe, 0.0)
    y = np.where(ok, y - y.sum(axis=1, keepdims=True) / safe, 0.0)
    scale = np.sqrt((x**2).sum(axis=1) * (y**2).sum(axis=1))
    with np.errstate(divide="ignore", invalid="ignore"):
        result = (x * y).sum(axis=1) / scale
    return np.where((n >= min_assets) & (scale > 1e-12), result, np.nan)


def rank_correlation(x: np.ndarray, y: np.ndarray, min_assets: int = 5) -> np.ndarray:
    """Spearman correlation per date (RankIC when ``y`` is a forward return)."""
    ok = np.isfinite(x) & np.isfinite(y)
    return row_correlation(rank_rows(np.where(ok, x, np.nan)), rank_rows(np.where(ok, y, np.nan)), min_assets)


def residual_ranks(factor: np.ndarray, controls: list[np.ndarray]) -> np.ndarray:
    """What is left of the factor's ranks after a per-date regression on the controls."""
    target = rank_rows(factor)
    columns = [rank_rows(c) for c in controls]
    out = np.full_like(target, np.nan)
    for t in range(len(target)):
        ok = np.isfinite(target[t]) & np.all([np.isfinite(c[t]) for c in columns], axis=0)
        if ok.sum() < len(columns) + 5:
            continue
        design = np.column_stack([np.ones(ok.sum()), *[c[t, ok] for c in columns]])
        beta, *_ = np.linalg.lstsq(design, target[t, ok], rcond=None)
        rest = target[t, ok] - design @ beta
        if rest.std() > 1e-6:
            out[t, ok] = rest
    return out


def newey_west_t(series: np.ndarray, lag: int) -> float:
    """t-statistic of the mean, allowing for autocorrelation up to ``lag``.

    Five-day labels computed every day overlap, so daily ICs are not independent
    and the textbook t-statistic is too large.
    """
    x = series[np.isfinite(series)]
    n = len(x)
    if n < max(10, 2 * lag):
        return math.nan
    e = x - x.mean()
    variance = e @ e / n
    for k in range(1, lag + 1):
        variance += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean() / math.sqrt(variance / n)) if variance > 0 else math.nan


def upper_tail(t: float) -> float:
    """One-sided p-value under the normal approximation."""
    return math.nan if math.isnan(t) else 0.5 * math.erfc(t / math.sqrt(2))


def group_returns(factor: np.ndarray, label: np.ndarray, groups: int) -> tuple[list[float], np.ndarray]:
    """Mean forward return of each factor quantile, and the daily top-minus-bottom gap."""
    ok = np.isfinite(factor) & np.isfinite(label)
    ranks = rank_rows(np.where(ok, factor, np.nan))
    bucket = np.ceil(ranks * groups - 1e-9)
    daily = np.full((len(factor), groups), np.nan)
    for g in range(1, groups + 1):
        member = bucket == g
        count = member.sum(axis=1)
        total = np.where(member, label, 0.0).sum(axis=1)
        daily[:, g - 1] = np.where(count > 0, total / np.maximum(count, 1), np.nan)
    daily = daily[ok.any(axis=1)]
    if not len(daily):
        return [math.nan] * groups, np.array([])
    counts = np.isfinite(daily).sum(axis=0)
    means = np.where(counts > 0, np.nansum(daily, axis=0) / np.maximum(counts, 1), np.nan)
    return [float(v) for v in means], daily[:, -1] - daily[:, 0]


def monotonicity(means: list[float]) -> float:
    """Spearman correlation between group order and group return."""
    values = np.array(means)
    if not np.isfinite(values).all() or np.ptp(values) == 0:
        return math.nan
    order = np.arange(len(values), dtype=float)
    return float(np.corrcoef(order, pd.Series(values).rank().to_numpy())[0, 1])


def top_group_turnover(factor: np.ndarray, groups: int, lag: int = 1) -> float:
    """Average share of the top group replaced ``lag`` days later."""
    top = rank_rows(factor) > 1 - 1 / groups + 1e-9
    size = top.sum(axis=1)
    stay = (top[lag:] & top[:-lag]).sum(axis=1)
    valid = (size[lag:] > 0) & (size[:-lag] > 0)
    return float(np.mean(1 - stay[valid] / size[lag:][valid])) if valid.any() else math.nan
