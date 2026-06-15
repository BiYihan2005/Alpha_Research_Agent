import pytest

from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.sample_generator import generate_sample_data
from alpha_agent.dsl.parser import evaluate_formula
from alpha_agent.dsl.validator import validate_formula


def test_legal_formula_executes(tmp_path):
    path = tmp_path / "sample.csv"
    generate_sample_data(path, days=40, assets=8)
    data = load_ohlcv_csv(path)
    factor = evaluate_formula("-rank(delta(close, 5)) * rank(volume / ts_mean(volume, 10))", data)
    assert factor.notna().any()


def test_illegal_formula_rejected():
    result = validate_formula("__import__('os').system('echo bad')")
    assert not result["ok"]


def test_missing_variable_raises(tmp_path):
    path = tmp_path / "sample.csv"
    generate_sample_data(path, days=20, assets=4)
    data = load_ohlcv_csv(path).drop(columns=["vwap"])
    with pytest.raises(ValueError):
        evaluate_formula("rank(vwap)", data)
