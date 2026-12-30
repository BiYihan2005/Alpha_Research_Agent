"""Check source disclosure and candidate verdicts through the workbench report."""

from datetime import datetime, timedelta

import pytest


@pytest.mark.parametrize("dataset", ["stall", "us8"])
def test_report_identifies_data_before_results(service, run, dataset):
    record = run(service, dataset=dataset)
    report = service.call("report", {"run_id": record["run_id"]})["markdown"]
    data = record["dataset"]
    context = report.split("## 3. 候选与结果")[0]
    assert data["name"] in context and data["caution"] in context
    assert datetime.fromisoformat(record["created_at"]).utcoffset() == timedelta(0)
    if dataset == "stall":
        assert "人为植入" in context and "0.35%" in context
    else:
        assert data["source"] in context
        assert "人为植入" not in context
        assert record["conclusion"]["level"] == "insufficient"


@pytest.mark.parametrize("dataset", ["stall", "null"])
def test_report_keeps_failed_candidates_out_of_the_pass_count(service, run, dataset):
    record = run(service, dataset=dataset)
    report = service.call("report", {"run_id": record["run_id"]})["markdown"]
    candidates = [r for r in record["results"] if r["role"] == "candidate"]
    passed = [r for r in candidates if r["status"] == "passed"]
    failed = [r for r in candidates if r["status"] == "failed"]
    assert failed
    for result in failed:
        assert f"| {result['title']} | `{result['formula']}` | 未通过 |" in report
        assert result["reason"] in report
    if dataset == "stall":
        assert passed and f"有 {len(passed)} 个通过全部检验" in report
    else:
        assert not passed and "没有候选通过全部检验" in report
