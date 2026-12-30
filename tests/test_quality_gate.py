import pytest

from alpha_agent.datasets.providers.sample_provider import SampleProvider
from alpha_agent.dsl.parser import evaluate_formula
from alpha_agent.evaluation.evaluator import evaluate_factor
from alpha_agent.evaluation.quality_gate import apply_quality_gate


def test_quality_gate_accepts_good_factor():
    metrics = {
        "valid_ratio": 0.95,
        "mean_rank_ic_5d": 0.03,
        "icir_5d": 0.3,
        "max_corr_with_existing": 0.2,
        "complexity_score": 6,
    }
    assert apply_quality_gate(metrics)["status"] == "accepted"


def test_quality_gate_rejects_bad_factor():
    metrics = {
        "valid_ratio": 0.2,
        "mean_rank_ic_5d": 0.0,
        "icir_5d": 0.0,
        "max_corr_with_existing": 0.9,
        "complexity_score": 30,
    }
    result = apply_quality_gate(metrics)
    assert result["status"] == "rejected"
    assert result["failure_reasons"]


def test_constant_series_fails_even_if_formula_references_a_field(tmp_path):
    data = SampleProvider(tmp_path / "panel.csv").load_panel()
    formula = "close - close"
    factor = evaluate_formula(formula, data)
    metrics = evaluate_factor("constant", formula, factor, data)
    assert metrics["valid_ratio"] == 1
    result = apply_quality_gate(metrics)
    assert result["status"] == "rejected"
    assert "mean_rank_ic_5d is missing or non-finite" in result["failure_reasons"]


@pytest.mark.parametrize("key", ["mean_rank_ic_5d", "icir_5d"])
@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), -float("inf")])
def test_nonfinite_metric_fails_independently(key, value):
    metrics = {"valid_ratio": 1, "mean_rank_ic_5d": -0.05, "icir_5d": 0.3, "complexity_score": 1}
    metrics[key] = value
    result = apply_quality_gate(metrics)
    assert result["status"] == "rejected"
    assert result["failure_reasons"] == [f"{key} is missing or non-finite"]
