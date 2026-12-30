"""Synthetic markets with a known answer.

Real data never tells us whether a verdict was right. These panels do, because we
decide what is planted:

* ``stall``  after heavy volume without a matching rise, the next five days drift down
* ``null``   prices ignore volume and their own past: nothing to find
* ``break``  the ``stall`` effect exists in the first 55% of the sample, then stops

The planted rule is an event ("volume above 1.6x its average and a five-day gain
below 0.5%"). It is deliberately not the formula being tested.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SCENARIOS = ("stall", "null", "break")
INDUSTRIES = ["Tech", "Finance", "Healthcare", "Consumer", "Energy"]


def simulate(scenario: str, seed: int = 7, assets: int = 60, days: int = 480, drift: float = 0.0035) -> pd.DataFrame:
    """Simulate long-format daily prices. Same arguments always give the same rows."""
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario: {scenario}")
    rng = np.random.default_rng(seed)
    warmup = 25
    total = days + warmup
    beta = rng.normal(1.0, 0.25, assets)
    sigma = rng.uniform(0.012, 0.024, assets)
    market = rng.normal(0.0002, 0.008, total)
    noise = rng.normal(0, 1, (total, assets)) * sigma

    # Volume: slow-moving level, daily noise and occasional bursts lasting two days.
    level = np.zeros((total, assets))
    shocks = rng.normal(0, 0.10, (total, assets))
    for t in range(1, total):
        level[t] = 0.9 * level[t - 1] + shocks[t]
    burst = np.where(rng.random((total, assets)) < 0.05, rng.uniform(0.6, 1.4, (total, assets)), 0)
    burst[1:] += 0.6 * burst[:-1]
    base = rng.uniform(13.0, 15.5, assets)
    volume = np.exp(base + level + rng.normal(0, 0.18, (total, assets)) + burst)

    returns = np.zeros((total, assets))
    pending = np.zeros((total + 6, assets))
    last_day = {"stall": total, "null": 0, "break": warmup + int(days * 0.55)}[scenario]
    for t in range(total):
        returns[t] = beta * market[t] + noise[t] + pending[t]
        if 20 <= t < last_day:
            surge = volume[t] / volume[t - 19 : t + 1].mean(axis=0) > 1.6
            weak = returns[t - 4 : t + 1].sum(axis=0) < 0.005
            pending[t + 1 : t + 6] -= drift * (surge & weak)

    close = np.exp(np.log(rng.uniform(8, 60, assets)) + np.cumsum(returns, axis=0))
    previous = np.vstack([close[:1], close[:-1]])
    open_ = previous * np.exp(0.3 * returns + rng.normal(0, 0.003, (total, assets)))
    high = np.maximum(open_, close) * np.exp(np.abs(rng.normal(0, 0.006, (total, assets))))
    low = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, 0.006, (total, assets))))

    dates = pd.bdate_range("2023-01-02", periods=days)
    names = [f"SYN{i:03d}" for i in range(assets)]
    keep = slice(warmup, None)
    return pd.DataFrame({
        "date": np.repeat(dates, assets),
        "asset": np.tile(names, days),
        "open": open_[keep].ravel().round(4), "high": high[keep].ravel().round(4),
        "low": low[keep].ravel().round(4), "close": close[keep].ravel().round(4),
        "volume": volume[keep].ravel().round(0),
        "industry": np.tile([INDUSTRIES[i % 5] for i in range(assets)], days),
    }).assign(high=lambda d: d[["open", "high", "close"]].max(axis=1), low=lambda d: d[["open", "low", "close"]].min(axis=1))
