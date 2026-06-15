"""Whitelisted factor DSL operators."""

from __future__ import annotations

import numpy as np
import pandas as pd

EPS = 1e-12


def _clean(x: pd.Series) -> pd.Series:
    return x.replace([np.inf, -np.inf], np.nan)


def _by_date(x: pd.Series):
    return x.groupby(level="date", group_keys=False)


def _by_asset(x: pd.Series):
    return x.groupby(level="asset", group_keys=False)


def _min_periods(n: int, floor: int = 2) -> int:
    return int(np.maximum(floor, int(n) // 2))


def rank(x: pd.Series) -> pd.Series:
    """Cross-sectional percentile rank by date."""
    return _by_date(_clean(x)).rank(pct=True)


def zscore(x: pd.Series) -> pd.Series:
    """Cross-sectional z-score by date."""
    def calc(s: pd.Series) -> pd.Series:
        std = s.std(ddof=0)
        return (s - s.mean()) / (std if std and not np.isnan(std) else np.nan)
    return _by_date(_clean(x)).transform(calc)


def scale(x: pd.Series) -> pd.Series:
    """Scale by cross-sectional absolute sum."""
    def calc(s: pd.Series) -> pd.Series:
        denom = s.abs().sum()
        return s / (denom if denom else np.nan)
    return _by_date(_clean(x)).transform(calc)


def normalize(x: pd.Series) -> pd.Series:
    """WorldQuant-style cross-sectional normalization."""
    return zscore(x)


def quantile(x: pd.Series) -> pd.Series:
    """Cross-sectional percentile buckets in [0, 1]."""
    return rank(x)


def winsorize(x: pd.Series, limit: float = 0.05) -> pd.Series:
    """Cross-sectional quantile clipping."""
    def calc(s: pd.Series) -> pd.Series:
        return s.clip(s.quantile(limit), s.quantile(1 - limit))
    return _by_date(_clean(x)).transform(calc)


def demean(x: pd.Series) -> pd.Series:
    """Cross-sectional de-mean by date."""
    return _by_date(_clean(x)).transform(lambda s: s - s.mean())


def delay(x: pd.Series, n: int) -> pd.Series:
    """Lag by asset."""
    return _by_asset(_clean(x)).shift(int(n))


def ts_delay(x: pd.Series, n: int) -> pd.Series:
    return delay(x, n)


def delta(x: pd.Series, n: int) -> pd.Series:
    """Difference against an asset-wise lag."""
    return _clean(x) - delay(x, int(n))


def ts_delta(x: pd.Series, n: int) -> pd.Series:
    return delta(x, n)


def ts_mean(x: pd.Series, n: int) -> pd.Series:
    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).mean().droplevel(0)


def ts_std(x: pd.Series, n: int) -> pd.Series:
    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).std().droplevel(0)


def ts_std_dev(x: pd.Series, n: int) -> pd.Series:
    return ts_std(x, n)


def ts_min(x: pd.Series, n: int) -> pd.Series:
    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).min().droplevel(0)


def ts_max(x: pd.Series, n: int) -> pd.Series:
    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).max().droplevel(0)


def ts_sum(x: pd.Series, n: int) -> pd.Series:
    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).sum().droplevel(0)


def ts_product(x: pd.Series, n: int) -> pd.Series:
    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).apply(np.prod, raw=True).droplevel(0)


def ts_count_nans(x: pd.Series, n: int) -> pd.Series:
    return _by_asset(x).rolling(int(n), min_periods=1).apply(lambda a: np.isnan(a).sum(), raw=True).droplevel(0)


def ts_rank(x: pd.Series, n: int) -> pd.Series:
    """Asset-wise rolling percentile rank of the current value."""
    def pct_rank(a: np.ndarray) -> float:
        s = pd.Series(a)
        return float(s.rank(pct=True).iloc[-1])
    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).apply(pct_rank, raw=True).droplevel(0)


def ts_corr(x: pd.Series, y: pd.Series, n: int) -> pd.Series:
    df = pd.concat({"x": _clean(x), "y": _clean(y)}, axis=1)

    def calc(group: pd.DataFrame) -> pd.Series:
        return group["x"].rolling(int(n), min_periods=_min_periods(n, floor=3)).corr(group["y"])

    return df.groupby(level="asset", group_keys=False).apply(calc).sort_index()


def ts_cov(x: pd.Series, y: pd.Series, n: int) -> pd.Series:
    df = pd.concat({"x": _clean(x), "y": _clean(y)}, axis=1)

    def calc(group: pd.DataFrame) -> pd.Series:
        return group["x"].rolling(int(n), min_periods=_min_periods(n, floor=3)).cov(group["y"])

    return df.groupby(level="asset", group_keys=False).apply(calc).sort_index()


def ts_covariance(x: pd.Series, y: pd.Series, n: int) -> pd.Series:
    return ts_cov(x, y, n)


def ts_zscore(x: pd.Series, n: int) -> pd.Series:
    mean = ts_mean(x, n)
    std = ts_std(x, n)
    return (x - mean) / std.replace(0, np.nan)


def ts_scale(x: pd.Series, n: int) -> pd.Series:
    min_v = ts_min(x, n)
    max_v = ts_max(x, n)
    return (x - min_v) / (max_v - min_v).replace(0, np.nan)


def ts_decay_linear(x: pd.Series, n: int) -> pd.Series:
    weights = np.arange(1, int(n) + 1, dtype=float)
    weights = weights / weights.sum()

    def calc(a: np.ndarray) -> float:
        w = weights[-len(a) :]
        return float(np.nansum(a * w) / np.sum(w[~np.isnan(a)])) if np.any(~np.isnan(a)) else np.nan

    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).apply(calc, raw=True).droplevel(0)


def ts_arg_max(x: pd.Series, n: int) -> pd.Series:
    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).apply(np.nanargmax, raw=True).droplevel(0)


def ts_arg_min(x: pd.Series, n: int) -> pd.Series:
    return _by_asset(_clean(x)).rolling(int(n), min_periods=_min_periods(n)).apply(np.nanargmin, raw=True).droplevel(0)


def abs(x: pd.Series) -> pd.Series:  # noqa: A001
    return _clean(x).abs()


def log(x: pd.Series) -> pd.Series:
    return np.log(_clean(x).abs() + EPS)


def sign(x: pd.Series) -> pd.Series:
    return np.sign(_clean(x))


def signed_power(x: pd.Series, a: float) -> pd.Series:
    x = _clean(x)
    return np.sign(x) * np.power(np.abs(x), a)


def power(x: pd.Series, a: float) -> pd.Series:
    return signed_power(x, a)


def sqrt(x: pd.Series) -> pd.Series:
    return np.sqrt(_clean(x).clip(lower=0))


def reverse(x: pd.Series) -> pd.Series:
    return -_clean(x)


def inverse(x: pd.Series) -> pd.Series:
    return 1 / _clean(x).replace(0, np.nan)


def add(x: pd.Series, y: pd.Series | float) -> pd.Series:
    return _clean(x) + y


def subtract(x: pd.Series, y: pd.Series | float) -> pd.Series:
    return _clean(x) - y


def multiply(x: pd.Series, y: pd.Series | float) -> pd.Series:
    return _clean(x) * y


def divide(x: pd.Series, y: pd.Series | float) -> pd.Series:
    if isinstance(y, pd.Series):
        y = _clean(y).replace(0, np.nan)
    elif y == 0:
        y = np.nan
    return _clean(x) / y


def min(x: pd.Series, y: pd.Series | float) -> pd.Series:  # noqa: A001
    return pd.concat([_clean(x), y if isinstance(y, pd.Series) else pd.Series(y, index=x.index)], axis=1).min(axis=1)


def max(x: pd.Series, y: pd.Series | float) -> pd.Series:  # noqa: A001
    return pd.concat([_clean(x), y if isinstance(y, pd.Series) else pd.Series(y, index=x.index)], axis=1).max(axis=1)


def clip(x: pd.Series, lower: float, upper: float) -> pd.Series:
    return _clean(x).clip(lower, upper)


def is_nan(x: pd.Series) -> pd.Series:
    return x.isna()


def greater(x: pd.Series, y: pd.Series | float) -> pd.Series:
    return _clean(x) > y


def less(x: pd.Series, y: pd.Series | float) -> pd.Series:
    return _clean(x) < y


def equal(x: pd.Series, y: pd.Series | float) -> pd.Series:
    return _clean(x) == y


def not_equal(x: pd.Series, y: pd.Series | float) -> pd.Series:
    return _clean(x) != y


def if_else(condition: pd.Series, x: pd.Series | float, y: pd.Series | float) -> pd.Series:
    index = condition.index
    x_val = x if isinstance(x, pd.Series) else pd.Series(x, index=index)
    y_val = y if isinstance(y, pd.Series) else pd.Series(y, index=index)
    return pd.Series(np.where(condition.fillna(False), x_val, y_val), index=index)


def group_rank(x: pd.Series, group: pd.Series) -> pd.Series:
    df = pd.concat({"x": _clean(x), "group": group}, axis=1)
    return df.groupby([df.index.get_level_values("date"), "group"])["x"].rank(pct=True)


def group_zscore(x: pd.Series, group: pd.Series) -> pd.Series:
    df = pd.concat({"x": _clean(x), "group": group}, axis=1)

    def calc(s: pd.Series) -> pd.Series:
        std = s.std(ddof=0)
        return (s - s.mean()) / (std if std and not np.isnan(std) else np.nan)

    return df.groupby([df.index.get_level_values("date"), "group"])["x"].transform(calc)


def group_neutralize(x: pd.Series, group: pd.Series) -> pd.Series:
    df = pd.concat({"x": _clean(x), "group": group}, axis=1)
    return df["x"] - df.groupby([df.index.get_level_values("date"), "group"])["x"].transform("mean")


def group_mean(x: pd.Series, group: pd.Series) -> pd.Series:
    df = pd.concat({"x": _clean(x), "group": group}, axis=1)
    return df.groupby([df.index.get_level_values("date"), "group"])["x"].transform("mean")


def group_scale(x: pd.Series, group: pd.Series) -> pd.Series:
    df = pd.concat({"x": _clean(x), "group": group}, axis=1)

    def calc(s: pd.Series) -> pd.Series:
        denom = s.abs().sum()
        return s / (denom if denom else np.nan)

    return df.groupby([df.index.get_level_values("date"), "group"])["x"].transform(calc)


def industry_neutralize(x: pd.Series, industry: pd.Series | None = None) -> pd.Series:
    """Neutralize by industry when available, otherwise de-mean by date."""
    return group_neutralize(x, industry) if industry is not None else demean(x)


def market_cap_neutralize(x: pd.Series) -> pd.Series:
    """Placeholder for future regression neutralization."""
    return x


OPERATORS = {
    name: obj
    for name, obj in globals().items()
    if name
    in {
        "rank",
        "zscore",
        "scale",
        "normalize",
        "quantile",
        "winsorize",
        "demean",
        "delay",
        "delta",
        "ts_delay",
        "ts_delta",
        "ts_mean",
        "ts_std",
        "ts_std_dev",
        "ts_min",
        "ts_max",
        "ts_rank",
        "ts_sum",
        "ts_product",
        "ts_count_nans",
        "ts_corr",
        "ts_cov",
        "ts_covariance",
        "ts_zscore",
        "ts_scale",
        "ts_decay_linear",
        "ts_arg_max",
        "ts_arg_min",
        "abs",
        "log",
        "sign",
        "add",
        "subtract",
        "multiply",
        "divide",
        "inverse",
        "reverse",
        "power",
        "signed_power",
        "sqrt",
        "min",
        "max",
        "clip",
        "if_else",
        "is_nan",
        "greater",
        "less",
        "equal",
        "not_equal",
        "group_rank",
        "group_zscore",
        "group_neutralize",
        "group_mean",
        "group_scale",
        "industry_neutralize",
        "market_cap_neutralize",
    }
}
