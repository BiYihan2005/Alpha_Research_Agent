import pytest

from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.sample_generator import generate_sample_data
from alpha_agent.dsl.parser import evaluate_formula
from alpha_agent.dsl.validator import validate_formula


def test_open_variable_allowed(tmp_path):
    path = tmp_path / "sample.csv"
    generate_sample_data(path, days=30, assets=6)
    data = load_ohlcv_csv(path)
    result = validate_formula("rank(open)")
    assert result["ok"]
    factor = evaluate_formula("rank(open)", data)
    assert factor.notna().any()


def test_open_call_blocked():
    result = validate_formula("open(close)")
    assert not result["ok"]
    with pytest.raises(ValueError):
        validate = evaluate_formula  # keeps the assertion intent explicit
        validate("open(close)", None)
