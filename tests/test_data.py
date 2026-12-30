"""Alignment, missing rows and rejected inputs."""

import numpy as np
import pandas as pd
import pytest

from alpha_agent.data.loader import forward_return, load_ohlcv_csv
from alpha_agent.data.quality import DataQualityError
from alpha_agent.dsl.parser import evaluate_formula


def prices(days=30, assets=3):
    dates = pd.bdate_range("2024-01-01", periods=days)
    rows = [{"date": d, "asset": f"A{a}", "open": 10 + a + i, "high": 11 + a + i, "low": 9 + a + i, "close": 10.5 + a + i, "volume": 1000 + i}
            for i, d in enumerate(dates) for a in range(assets)]
    return pd.DataFrame(rows)


def test_label_starts_at_the_next_open():
    panel = load_ohlcv_csv(prices())
    label = forward_return(panel, 5).unstack("asset")["A0"]
    # Signal on day 0, buy at the open of day 1 (11), sell at the open of day 6 (16).
    assert label.iloc[0] == pytest.approx(16 / 11 - 1)
    assert label.iloc[-6:].isna().all()


def test_panel_stores_no_future_values():
    assert not [c for c in load_ohlcv_csv(prices()).columns if "fwd" in c or "future" in c]


def test_missing_rows_keep_the_calendar():
    raw = prices()
    day = sorted(raw["date"].unique())[10]
    panel = load_ohlcv_csv(raw[~((raw["asset"] == "A1") & (raw["date"] == day))])
    lagged = evaluate_formula("ts_delay(close, 5)", panel).unstack("asset")["A1"]
    close = panel["close"].unstack("asset")["A1"]
    # v0.1 counted rows, so every lag after a gap silently reached one day further back.
    assert lagged.iloc[12] == close.iloc[7]
    assert np.isnan(lagged.iloc[15])
    assert np.isnan(close.iloc[10])


@pytest.mark.parametrize("damage", [
    lambda d: d.drop(columns="volume"),
    lambda d: pd.concat([d, d.iloc[[0]]]),
    lambda d: d.assign(close=d["close"].where(d.index != 4, -1)),
    lambda d: d.assign(high=d["low"] - 1),
])
def test_broken_data_is_refused(damage):
    with pytest.raises(DataQualityError):
        load_ohlcv_csv(damage(prices()))
