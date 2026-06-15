"""Generate reproducible sample OHLCV panel data."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def generate_sample_data(path: str | Path = "data_sample/ohlcv_sample.csv", days: int = 120, assets: int = 20, seed: int = 42) -> Path:
    """Generate long-format OHLCV data with mild price/volume structure."""
    rng = np.random.default_rng(seed)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    dates = pd.bdate_range("2024-01-02", periods=days)
    asset_ids = [f"STK{i:03d}" for i in range(assets)]
    industries = ["Tech", "Finance", "Healthcare", "Consumer", "Energy"]
    rows = []
    for i, asset in enumerate(asset_ids):
        drift = rng.normal(0.0002, 0.0005)
        rets = np.zeros(days)
        shocks = rng.normal(0, 0.016, size=days)
        for j in range(days):
            recent = rets[max(0, j - 5) : j].sum()
            rets[j] = drift - 0.35 * recent + shocks[j]
        close = 20 * np.exp(np.cumsum(rets)) * (1 + i / assets)
        volume_base = rng.integers(500_000, 3_000_000)
        volume = volume_base * np.exp(rng.normal(0, 0.25, size=days))
        for j, date in enumerate(dates):
            c = close[j]
            o = c * (1 + rng.normal(0, 0.006))
            h = max(o, c) * (1 + abs(rng.normal(0, 0.008)))
            l = min(o, c) * (1 - abs(rng.normal(0, 0.008)))
            vwap = (o + h + l + c) / 4
            vol = float(volume[j])
            rows.append(
                {
                    "date": date.strftime("%Y-%m-%d"),
                    "asset": asset,
                    "open": o,
                    "high": h,
                    "low": l,
                    "close": c,
                    "volume": vol,
                    "amount": vol * vwap,
                    "vwap": vwap,
                    "industry": industries[i % len(industries)],
                    "market_cap": c * rng.uniform(50_000_000, 200_000_000),
                }
            )
    pd.DataFrame(rows).to_csv(out, index=False)
    return out


if __name__ == "__main__":
    print(generate_sample_data())
