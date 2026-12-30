import pytest

from alpha_agent.agents.report_agent import ReportAgent


@pytest.mark.parametrize("provider", ["sample", "csv", "yfinance"])
def test_report_identifies_provider_and_limits_synthetic_warning_to_sample(tmp_path, provider):
    path = ReportAgent().write_report(
        "demo", {}, [], [], data_context={"provider": provider}, path=tmp_path / "report.md"
    )
    report = path.read_text(encoding="utf-8")
    assert f"- 数据源：{provider}" in report
    assert "本轮无符合条件的因子" in report
    if provider == "sample":
        assert report.index("-0.35") < report.index("因子评价结果排行榜")
    else:
        assert "合成数据" not in report
        assert "sample" not in report


def test_report_never_recommends_a_higher_scoring_rejected_candidate(tmp_path):
    metrics = {
        "mean_rank_ic_5d": 0.1, "icir_5d": 0.2, "group_return_spread_5d": 0.01,
        "turnover": 0.3, "valid_ratio": 1, "complexity_score": 1, "max_corr_with_existing": 0,
    }
    results = [
        dict(metrics, factor_name="A", formula="close", status="accepted", final_score=1),
        dict(metrics, factor_name="B", formula="open", status="rejected", final_score=2,
             failure_reasons=["failed gate"]),
    ]
    path = ReportAgent().write_report("demo", {}, [], results, path=tmp_path / "report.md")
    report = path.read_text(encoding="utf-8")
    assert "`A` 在通过筛选的因子中综合评分最高" in report
    assert "`B`: rejected，failed gate" in report
