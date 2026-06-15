from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.sample_generator import generate_sample_data
from alpha_agent.dsl.parser import evaluate_formula
from alpha_agent.dsl.validator import validate_formula


def test_ts_delta_and_delta_alias_work(tmp_path):
    path = tmp_path / "sample.csv"
    generate_sample_data(path, days=40, assets=8)
    data = load_ohlcv_csv(path)
    assert validate_formula("ts_delta(close, 5)")["ok"]
    assert validate_formula("delta(close, 5)")["ok"]
    new = evaluate_formula("ts_delta(close, 5)", data)
    old = evaluate_formula("delta(close, 5)", data)
    assert new.equals(old)
