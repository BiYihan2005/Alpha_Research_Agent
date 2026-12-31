"""Offline checks for the fixed Shanghai daily sample and its public provenance."""

import numpy as np

from alpha_agent.datasets.library import load_builtin


def test_cn30_covers_a_fixed_panel_of_real_shanghai_stocks():
    dataset = load_builtin("cn30")
    summary = dataset.summary()
    assert summary["kind"] == "public"
    assert (summary["start"], summary["end"]) == ("2024-01-02", "2025-12-31")
    assert summary["assets"] == 30 and summary["days"] == 485
    assert all(check["status"] == "pass" for check in summary["checks"])
    frame = dataset.panel
    assert len(frame) == 14_550 and frame.index.is_unique
    assert all(asset.endswith(".SH") for asset in dataset.assets)
    assert frame.loc[("2024-01-02", "600519.SH"), "close"] == 1685.01
    assert frame.loc[("2025-12-31", "600519.SH"), "close"] == 1377.18
    assert (frame.volume > 0).all()
    np.testing.assert_allclose(frame.vwap, frame.amount / frame.volume, rtol=0, atol=0.00000051)


def test_cn30_uses_rules_and_discloses_limitations_in_report(service, run):
    record = run(service, dataset="cn30", mode="rules")
    assert record["mode"] == "rules"
    assert any(r.get("in_sample") for r in record["results"] if r["role"] == "candidate")
    report = service.call("report", {"run_id": record["run_id"]})["markdown"]
    for phrase in ("zcxi/suju", "CC BY 4.0", "复权", "幸存者偏差"):
        assert phrase in report


def test_chart_selection_preserves_close_to_close_window_without_guessing_direction(service):
    selection = service.call("selection", {
        "dataset": "cn30", "asset": "600036.SH", "start": "2025-11-03", "end": "2025-11-17",
    })
    assert "11 个交易日" in selection["facts"][0]
    plan = service.call("plan", {"question": selection["question"], "dataset": "cn30"})
    assert plan["status"] == "needs_input"
    assert plan["intent"]["lookback"] == 10 and plan["horizon"] == 5
