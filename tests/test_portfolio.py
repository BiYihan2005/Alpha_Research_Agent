"""Portfolio backtest, checked against values worked out by hand."""

import numpy as np
import pandas as pd
import pytest

from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.scenarios import simulate
from alpha_agent.evaluation.portfolio import backtest, statistics
from alpha_agent.evaluation.protocol import EvalSpec, evaluate, split_dates

DAYS = pd.bdate_range("2024-01-01", periods=40)


def market(days=7, shares=5):
    """Share 4 always has the highest factor value. Its price doubles once; the others stay put."""
    opens = np.full((days, shares), 10.0)
    factor = np.tile(np.arange(shares, dtype=float), (days, 1))
    return factor, opens


def run(factor, opens, spec, direction=1, rows=None):
    return backtest(factor, opens, rows or slice(0, len(factor)), direction, spec, DAYS[: len(factor)])


def test_value_curve_by_hand():
    factor, opens = market()
    opens[2:, 4] = 20  # Bought at the open of day 1, doubled by the open of day 2.
    result = run(factor, opens, EvalSpec(horizon=1, cost=0.0))
    assert result["first"] == 1 and result["rebalances"] == 5
    assert result["nav"] == [1, 2, 2, 2, 2, 2]
    assert result["benchmark"] == [1, 1.2, 1.2, 1.2, 1.2, 1.2]  # One of five shares doubled.
    assert result["portfolio"]["total"] == pytest.approx(1) and result["market"]["total"] == pytest.approx(0.2)
    assert result["turnover"] == 0 and result["size"] == 1 and result["win_rate"] == pytest.approx(1 / 5)


def test_direction_picks_the_other_end():
    factor, opens = market()
    opens[2:, 0] = 5
    assert run(factor, opens, EvalSpec(horizon=1, cost=0.0), -1)["nav"][-1] == 0.5
    assert run(factor, opens, EvalSpec(horizon=1, cost=0.0), 1)["nav"][-1] == 1


def test_costs_are_paid_on_what_is_traded():
    """The favoured share changes every day: one purchase, then a sale and a purchase each time."""
    factor, opens = market()
    factor[1::2] = factor[1::2, ::-1]
    result = run(factor, opens, EvalSpec(horizon=1, cost=0.01))
    assert result["portfolio"]["total"] == pytest.approx(0.99 * 0.98**4 - 1)
    assert result["turnover"] == pytest.approx(1) and result["market"]["total"] == 0


def test_shares_drift_between_rebalances():
    """Two equal positions, one doubles: worth 1.5, and a third of it must be moved to be equal again."""
    factor, opens = market(days=8, shares=10)
    opens[2:, 9] = 20
    result = run(factor, opens, EvalSpec(horizon=5, cost=0.0), rows=slice(0, 2))
    assert result is None  # One holding period says nothing.
    result = run(factor, opens, EvalSpec(horizon=1, cost=0.0))
    assert result["nav"][1] == 1.5 and result["turnover"] == pytest.approx((1 / 6 + 1 / 6) / 2 / 5)


def test_nothing_after_the_segment_is_used():
    """Prices and factor values from the out-of-sample part must not touch the in-sample curve."""
    rng = np.random.default_rng(1)
    spec = EvalSpec(horizon=5)
    factor, opens = rng.normal(size=(40, 20)), 10 * np.exp(np.cumsum(rng.normal(0, 0.02, (40, 20)), axis=0))
    inside, outside = split_dates(40, spec)
    before = run(factor, opens, spec, rows=inside)
    factor[outside], opens[outside] = 99, 99
    assert run(factor, opens, spec, rows=inside) == before


def test_a_share_that_cannot_be_bought_is_left_out():
    factor, opens = market(shares=10)
    opens[1, 9] = np.nan  # Shares 8 and 9 are favoured; 9 has no price on the entry day.
    opens[2:, 8] = 20
    result = run(factor, opens, EvalSpec(horizon=1, cost=0.0))
    assert result["nav"][1] == 2


def test_a_share_that_stops_trading_keeps_its_last_price():
    factor, opens = market()
    opens[2, 4], opens[3:, 4] = np.nan, 20
    assert run(factor, opens, EvalSpec(horizon=1, cost=0.0), rows=slice(0, 2))["nav"] == [1, 1, 1]


def test_left_out_days_shift_the_entry():
    factor, opens = np.tile(np.arange(5.0), (40, 1)), np.full((40, 5), 10.0)
    result = run(factor, opens, EvalSpec(horizon=20, skip=5))
    assert result["first"] == 6 and result["holding"] == 15 and result["rebalances"] == 2 and len(result["nav"]) == 31


def test_statistics_by_hand():
    days = pd.DatetimeIndex(["2023-01-01", "2023-04-01", "2023-10-01", "2024-01-01"])
    found = statistics(np.array([1, 1.5, 0.75, 1.21]), days)
    assert found["total"] == pytest.approx(0.21) and found["annual"] == pytest.approx(1.21 ** (365.25 / 365) - 1)
    assert found["drawdown"] == -0.5 and (found["drawdown_start"], found["drawdown_end"]) == ("2023-04-01", "2023-10-01")


def test_out_of_sample_stays_closed_unless_the_gate_opened_it():
    panels = {name: load_ohlcv_csv(simulate(name)) for name in ("stall", "null")}
    joint = "rank(volume / ts_mean(volume, 20)) * (1 - rank(close / ts_delay(close, 5)))"
    good, bad = (evaluate(joint, panels[name], -1, EvalSpec()) for name in ("stall", "null"))
    assert good["portfolio"]["out_sample"]["rebalances"] > 10 and good["portfolio"]["in_sample"]["end"] < good["portfolio"]["out_sample"]["start"]
    assert bad["portfolio"]["in_sample"] and bad["portfolio"]["out_sample"] is None and bad["regression"]["out_sample"] is None
    assert not {"portfolio", "regression"} & {c["id"] for c in good["checks"]}  # Described, never judged.
