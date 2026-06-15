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
