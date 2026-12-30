import inspect

import pytest

from alpha_agent.dsl.operator_registry import list_operators
from alpha_agent.dsl.operators import OPERATORS
from alpha_agent.dsl.parser import evaluate_formula
from alpha_agent.dsl.validator import argument_kinds, validate_formula


@pytest.mark.parametrize("formula", [
    "ts_delay(close, -5)",
    "ts_delta(close, -5)",
    "rank(delay(close, -5))",
    "delta(close, -5)",
    "ts_cov(close, volume, -3)",
    "ts_corr(close, volume, -3)",
])
def test_negative_window_rejected(formula):
    result = validate_formula(formula)
    assert not result["ok"]
    assert result["error_type"] == "look_ahead"
    with pytest.raises(ValueError, match="时间泄漏"):
        evaluate_formula(formula, None)  # must fail before reading the panel


def test_zero_window_rejected():
    result = validate_formula("ts_mean(close, 0)")
    assert not result["ok"]
    assert result["error_type"] == "window"


@pytest.mark.parametrize("window", ["1 - 6", "volume", "2.5", "0.1", "'-5'", "True", "-0", "+0"])
def test_window_requires_positive_integer_literal(window):
    result = validate_formula(f"ts_delay(close, {window})")
    assert not result["ok"]
    assert result["error_type"] == "window"


@pytest.mark.parametrize("formula", ["5", "rank(5)", "1 + 2", "ts_delta(8, 3)"])
def test_constant_formula_rejected(formula):
    result = validate_formula(formula)
    assert not result["ok"]
    assert result["error_type"] == "no_field"


@pytest.mark.parametrize("formula", [
    "ts_delay(close, 5)",
    "-rank(ts_delta(close, 5)) * rank(volume / ts_mean(volume, 20))",
    "ts_delay(close, +1)",
    "ts_corr(close, -volume, 5)",
    "ts_cov(close, volume, 5)",
    "multiply(rank(open), -5)",
    "rank(return)",
])
def test_valid_window_still_passes(formula):
    assert validate_formula(formula)["ok"]


def test_registry_covers_time_series_windows_and_aliases():
    for spec in list_operators(implemented=True):
        if spec.category != "Time Series":
            continue
        params = list(inspect.signature(OPERATORS[spec.name]).parameters)
        kinds = argument_kinds(spec.signature)
        assert [i for i, kind in enumerate(kinds) if kind == "window"] == [params.index("n")]
        for name in (spec.name, *spec.aliases):
            args = ", ".join("-1" if p == "n" else "close" for p in params)
            assert validate_formula(f"{name}({args})")["error_type"] == "look_ahead"


@pytest.mark.parametrize("formula", [
    "rank(delay(close, n=-5))",
    "delta(n=-5, x=close)",
    "ts_corr(close, y=volume, n=-3)",
    "ts_delay(n=+1, x=close)",
    "ts_cov(x=close, y=volume, n=5)",
    "ts_delay(close, **volume)",
    "ts_delay(close, days=5)",
    "ts_delay(n=5, n=-5)",
])
def test_keyword_windows_rejected_by_positional_dsl(formula):
    result = validate_formula(formula)
    assert not result["ok"]
    assert result["error_type"] == "signature"
