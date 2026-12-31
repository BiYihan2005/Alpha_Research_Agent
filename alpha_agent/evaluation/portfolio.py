"""What holding the favoured group would have looked like. A description, never a condition.

One rule, fixed before any number is seen: at each rebalance buy the group the hypothesis
favours, in equal weights, at the open after the signal; hold for the forecast window; pay
``spec.cost`` on everything bought or sold. The benchmark holds every stock that could be
ranked that day, in equal weights and without costs.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from alpha_agent.evaluation import metrics as m


def statistics(nav: np.ndarray, dates: pd.DatetimeIndex) -> dict:
    """Usual summary of a value curve. The risk-free rate is taken as zero."""
    years = max((dates[-1] - dates[0]).days / 365.25, 1e-9)
    daily = nav[1:] / nav[:-1] - 1
    per_year = len(daily) / years  # About 244 for A-shares, 365 for coins.
    spread = float(daily.std(ddof=1)) if len(daily) > 1 else math.nan
    peak = np.maximum.accumulate(nav)
    fall = nav / peak - 1
    low = int(fall.argmin())
    top = int(nav[: low + 1].argmax())
    return {
        "total": float(nav[-1] / nav[0] - 1), "annual": float((nav[-1] / nav[0]) ** (1 / years) - 1),
        "volatility": spread * math.sqrt(per_year), "sharpe": float(daily.mean()) / spread * math.sqrt(per_year) if spread > 0 else math.nan,
        "drawdown": float(fall[low]), "drawdown_start": f"{dates[top]:%Y-%m-%d}", "drawdown_end": f"{dates[low]:%Y-%m-%d}",
    }


def hold(weights: np.ndarray, prices: np.ndarray) -> np.ndarray:
    """Value of each position over one holding period, starting from ``weights``. Nothing is traded inside it."""
    with np.errstate(invalid="ignore", divide="ignore"):
        growth = prices / prices[0]
    return np.where(weights > 0, weights * np.where(np.isfinite(growth), growth, 1.0), 0.0)


def backtest(matrix: np.ndarray, opens: np.ndarray, rows: slice, direction: int, spec, dates: pd.DatetimeIndex) -> dict | None:
    """Run the rule over one segment. ``None`` when fewer than two holding periods fit.

    A stock with no open on the entry day cannot be bought and its share goes to the others.
    A stock that stops trading while held keeps its last price until the next rebalance.
    """
    last = min(rows.stop, len(matrix) - spec.horizon - 1)
    ready = np.flatnonzero(np.isfinite(matrix[rows.start : last]).sum(axis=1) >= max(spec.groups, 5))
    if not len(ready):
        return None
    signals = range(rows.start + int(ready[0]), last, spec.holding)
    if len(signals) < 2:
        return None
    values = pd.DataFrame(opens).ffill().to_numpy()
    favoured = m.rank_rows(direction * matrix[list(signals)]) > 1 - 1 / spec.groups + 1e-9
    first = signals[0] + 1 + spec.skip
    nav, base = [1.0], [1.0]
    held = np.zeros(matrix.shape[1])
    turnover, ahead, sizes = [], 0, []
    for k, day in enumerate(signals):
        start = day + 1 + spec.skip
        stop = start + spec.holding
        tradable = np.isfinite(opens[start])
        group, everyone = favoured[k] & tradable, np.isfinite(matrix[day]) & tradable
        window = values[start : stop + 1]
        weights = group / max(group.sum(), 1)
        traded = float(np.abs(weights - held).sum())
        nav[-1] *= 1 - spec.cost * traded
        parts = hold(weights, window)
        worth = parts.sum(axis=1) if group.any() else np.ones(len(window))  # Nothing to buy: stay in cash.
        market = hold(everyone / max(everyone.sum(), 1), window).sum(axis=1) if everyone.any() else np.ones(len(window))
        before, before_base = nav[-1], base[-1]
        nav += list(before * worth[1:])
        base += list(before_base * market[1:])
        held = parts[-1] / worth[-1]
        ahead += (worth[-1] * (1 - spec.cost * traded)) > market[-1]
        sizes.append(int(group.sum()))
        if k:
            turnover.append(traded / 2)
    curve, reference, days = np.array(nav), np.array(base), dates[first : first + len(nav)]
    mine, theirs = statistics(np.r_[1.0, curve[1:]], days), statistics(reference, days)
    return {
        "first": first, "nav": [round(float(v), 5) for v in curve], "benchmark": [round(float(v), 5) for v in reference],
        "start": f"{days[0]:%Y-%m-%d}", "end": f"{days[-1]:%Y-%m-%d}", "portfolio": mine, "market": theirs,
        "excess_annual": mine["annual"] - theirs["annual"], "rebalances": len(signals), "holding": spec.holding,
        "size": float(np.mean(sizes)), "turnover": float(np.mean(turnover)), "win_rate": ahead / len(signals),
    }
