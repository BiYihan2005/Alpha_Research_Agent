"""The return of days 6 to 20, rolling medians and control factors."""

import numpy as np
import pandas as pd
import pytest

from alpha_agent.data.loader import forward_return, load_ohlcv_csv
from alpha_agent.dsl.parser import evaluate_formula
from alpha_agent.evaluation.protocol import EvalSpec
from alpha_agent.research.intent import parse_question


def rising(days=40):
    dates = pd.bdate_range("2024-01-01", periods=days)
    return load_ohlcv_csv(pd.DataFrame({"date": dates, "asset": "A", "open": np.arange(10.0, 10 + days), "high": 90.0, "low": 1.0,
                                        "close": np.arange(10.0, 10 + days), "volume": np.arange(1, days + 1) ** 2}))


def test_days_six_to_twenty():
    label = forward_return(rising(), 20, 5)
    # Signal on day 0: the first five days end at the open of day 6 (16), the window at the open of day 21 (31).
    assert label.iloc[0] == pytest.approx(31 / 16 - 1) and label.iloc[-21:].isna().all()


def test_rolling_median_by_hand():
    values = evaluate_formula("ts_median(volume, 3)", rising())
    assert values.iloc[-1] == 39**2 and np.isnan(values.iloc[0])


def test_the_window_is_an_option_not_a_change():
    assert "skip" not in EvalSpec().to_dict() and EvalSpec(horizon=20, skip=5).to_dict()["skip"] == 5
    with pytest.raises(ValueError):
        EvalSpec(horizon=10, skip=5)
    assert parse_question("放量的股票，未来第 6 至 20 日会跑输吗？")["horizon"] == "6-20"
    assert parse_question("放量的股票，未来第 1-5 日会跑赢吗？")["horizon"] == 5


def test_an_unsupported_window_is_refused(service):
    assert "暂不支持" in service.call("plan", {"question": "放量的股票，未来第 3 至 9 日会跑输吗？", "dataset": "stall"})["error"]


def test_controls_are_checked_and_recorded(service):
    request = {"question": "成交量升高的股票，未来 5 日会跑赢吗？", "dataset": "stall", "formula": "volume / ts_mean(volume, 20)", "answers": {"outcome": "higher"}}
    assert "负窗口" in service.call("plan", {**request, "controls": {"x": "ts_delay(close, -1)"}})["error"]
    plan = service.call("plan", {**request, "controls": {"5 日涨跌": "close / ts_delay(close, 5)"}})
    record = service.call("start", {"plan": plan})
    record = service.call("step", {"run_id": record["run_id"]})
    assert [r["without"] for r in record["results"][0]["in_sample"]["increments"]] == ["5 日涨跌"]
