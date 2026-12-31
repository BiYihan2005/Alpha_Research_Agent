"""Known answers: metrics by hand, planted effects found, noise turned away."""

import numpy as np
import pandas as pd
import pytest
from conftest import JOINT

from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.scenarios import simulate
from alpha_agent.evaluation import metrics as m
from alpha_agent.evaluation import protocol
from alpha_agent.evaluation.protocol import ComputeError, EvalSpec, compute_factor, evaluate, split_dates

CONTROLS = {"volume": "rank(volume / ts_mean(volume, 20))", "price": "(1 - rank(close / ts_delay(close, 5)))"}


@pytest.fixture(scope="module")
def markets():
    return {name: load_ohlcv_csv(simulate(name, seed=7)) for name in ("stall", "null", "break")}


def failed(result):
    return {c["id"] for c in result["checks"] if not c["passed"]}


def test_metrics_match_a_hand_calculation():
    factor, future = np.array([[1.0, 2, 3, 4, 5]]), np.array([[0.1, 0.3, 0.2, 0.4, 0.5]])
    assert m.rank_correlation(factor, future)[0] == pytest.approx(0.9)  # 1 - 6*2/(5*24)
    assert m.row_correlation(factor, future)[0] == pytest.approx(np.corrcoef(factor[0], future[0])[0, 1])
    means, gap = m.group_returns(factor, future, 5)
    assert means == pytest.approx([0.1, 0.3, 0.2, 0.4, 0.5])
    assert gap[0] == pytest.approx(0.4)


def test_values_equal_up_to_rounding_share_a_rank():
    # 0.1 + 0.2 != 0.3 in floating point. Order must not depend on the machine.
    assert m.rank_rows(np.array([[0.1 + 0.2, 0.3, 1.0]]))[0].tolist() == pytest.approx([0.5, 0.5, 1.0])


def test_overlapping_labels_lower_the_t_value():
    noise = np.random.default_rng(0).normal(0.1, 1, 600)
    smooth = pd.Series(noise).rolling(5).mean().dropna().to_numpy()
    plain = smooth.mean() / smooth.std(ddof=1) * np.sqrt(len(smooth))
    assert abs(m.newey_west_t(smooth, 5)) < 0.7 * abs(plain)


def test_segments_do_not_share_label_days():
    spec = EvalSpec()
    inside, outside = split_dates(480, spec)
    assert inside.stop - 1 + 1 + spec.horizon < outside.start


def test_planted_effect_is_found(markets):
    result = evaluate(JOINT, markets["stall"], -1, EvalSpec(), controls=CONTROLS)
    assert result["verdict"] == "passed", failed(result)
    assert result["out_sample"]["rank_ic"] < 0


def test_same_formula_fails_when_nothing_is_there(markets):
    result = evaluate(JOINT, markets["null"], -1, EvalSpec(), controls=CONTROLS)
    assert result["verdict"] == "failed"
    assert result["out_sample"] is None  # Out-of-sample is not spent on a failed idea.


def test_expired_effect_is_stopped_out_of_sample(markets):
    assert failed(evaluate(JOINT, markets["break"], -1, EvalSpec(), controls=CONTROLS)) == {"out_sample"}


def test_strong_result_with_the_wrong_sign_fails(markets):
    # v0.1 used the absolute value and accepted this.
    result = evaluate(JOINT, markets["stall"], 1, EvalSpec())
    assert result["verdict"] == "failed"
    assert "direction" in failed(result)


def test_eight_stocks_are_never_enough(markets):
    raw = simulate("stall", seed=7)
    small = load_ohlcv_csv(raw[raw["asset"].isin(sorted(raw["asset"].unique())[:8])])
    assert evaluate(JOINT, small, -1, EvalSpec())["verdict"] == "insufficient"


def test_more_attempts_raise_the_bar(markets):
    need = [next(c["need"] for c in evaluate(JOINT, markets["stall"], -1, EvalSpec(), trials=n)["checks"] if c["id"] == "significance") for n in (1, 10)]
    assert "0.0500" in need[0] and "0.0050" in need[1]


def test_copy_of_an_accepted_factor_is_redundant(markets):
    known = compute_factor(JOINT, markets["stall"])[0]
    result = evaluate(f"{JOINT} * 2", markets["stall"], -1, EvalSpec(), peers=[("old", known)])
    assert "redundancy" in failed(result)


def test_leaking_operator_is_caught_even_if_the_validator_misses_it(markets, monkeypatch):
    def leaks(formula, data):
        return data["close"].groupby(level="asset").shift(-3)

    monkeypatch.setattr(protocol, "evaluate_formula", leaks)
    with pytest.raises(ComputeError) as caught:
        compute_factor("rank(close)", markets["null"])
    assert caught.value.kind == "leakage"


@pytest.mark.parametrize("formula, kind", [
    ("close - close", "constant"),
    ("ts_delay(ts_delay(ts_delay(ts_delay(close, 120), 120), 120), 120)", "empty"),
])
def test_useless_values_are_a_compute_failure(markets, formula, kind):
    with pytest.raises(ComputeError) as caught:
        compute_factor(formula, markets["null"])
    assert caught.value.kind == kind


def test_cost_is_charged_for_the_share_that_changes():
    # Two groups of two. After one day the favoured pair is replaced completely, after two it is back.
    factor = np.array([[1.0, 2, 3, 4], [4, 3, 2, 1], [1, 2, 3, 4], [4, 3, 2, 1]])
    label = np.where(factor > 2, 0.03, 0.01)
    assert m.top_group_turnover(factor, 2) == 1 and m.top_group_turnover(factor, 2, lag=2) == 0

    class Two:
        groups, holding, cost = 2, 1, 0.001

    found = protocol.after_cost(factor, label, slice(0, 4), 1, Two)
    assert found["gross"] == pytest.approx(0.01) and found["net"] == pytest.approx(0.008) and found["break_even"] == pytest.approx(0.005)
    # Expecting high scores to lag means favouring the lowest scores.
    assert protocol.after_cost(factor, label, slice(0, 4), -1, Two)["gross"] == pytest.approx(-0.01)


def test_descriptions_stay_inside_what_was_opened(markets):
    closed = evaluate(JOINT, markets["null"], -1, EvalSpec())
    assert closed["out_sample"] is None and closed["after_cost"]["out_sample"] is None
    assert not any(q["outside"] for q in closed["quarters"])
    opened = evaluate(JOINT, markets["stall"], -1, EvalSpec())
    assert opened["after_cost"]["out_sample"] and any(q["outside"] for q in opened["quarters"])
    assert [d["horizon"] for d in opened["decay"]] == [1, 5, 10, 20]
    assert next(d for d in opened["decay"] if d["horizon"] == 5)["rank_ic"] == pytest.approx(opened["in_sample"]["rank_ic"])


def test_decay_never_uses_out_of_sample_prices(markets):
    panel = markets["stall"].copy()
    dates = panel.index.levels[0]
    before = evaluate(JOINT, panel, -1, EvalSpec())["decay"]
    late = panel.index.get_level_values("date") >= dates[int(len(dates) * 0.6)]
    panel.loc[late, ["open", "high", "low", "close"]] *= np.random.default_rng(1).uniform(0.5, 2, (int(late.sum()), 1))
    after = evaluate(JOINT, panel, -1, EvalSpec())["decay"]
    assert [d["rank_ic"] for d in before] == pytest.approx([d["rank_ic"] for d in after])


def test_controls_never_open_the_held_out_days(service, run):
    # A control can pass every in-sample check. Its daily chart must still stop at the boundary.
    plan = service.call("plan", {"question": "放量但涨不动的股票，未来 5 日会跑输吗？", "dataset": "stall"})
    joint = next(c for c in plan["candidates"] if c["role"] == "candidate")
    plan["candidates"] = [{**joint, "role": "control", "controls": {}}]
    record = service.call("start", {"plan": plan})
    record = service.call("step", {"run_id": record["run_id"]})
    row = record["results"][0]
    assert row["status"] == "control" and row["out_sample"] is None and row["checks"] == []
    assert len(row["daily_rank_ic"]) <= len(record["dates"]) * 0.6
    assert not any(q["outside"] for q in row["quarters"]) and row["after_cost"]["out_sample"] is None
