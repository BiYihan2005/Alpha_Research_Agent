from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.sample_generator import generate_sample_data
from alpha_agent.dsl.parser import evaluate_formula
from alpha_agent.evaluation.evaluator import evaluate_factor


def test_evaluator_outputs_metrics(tmp_path):
    path = tmp_path / "sample.csv"
    generate_sample_data(path, days=60, assets=10)
    data = load_ohlcv_csv(path)
    formula = "-rank(delta(close, 5)) * rank(volume / ts_mean(volume, 10))"
    factor = evaluate_formula(formula, data)
    metrics = evaluate_factor("demo", formula, factor, data, expected_direction="negative")
    assert "mean_rank_ic_5d" in metrics
    assert "group_return_spread_5d" in metrics
    assert "turnover" in metrics
    assert metrics["valid_ratio"] > 0
