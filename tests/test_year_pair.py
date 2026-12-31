"""Exercise the JS comparison and real engine together, offline, with no model calls."""

import json
import shutil
import subprocess

import numpy as np
import pytest
from conftest import QUESTION, ROOT

from alpha_agent.evaluation.protocol import label_matrix


def test_years_split_before_returns_and_forward_labels(service):
    full = service.load("cn30")
    first, second = (service.load(f"cn30-{year}") for year in (2024, 2025))
    assert first.assets == second.assets == full.assets
    assert first.dates.intersection(second.dates).empty
    assert first.dates.append(second.dates).equals(full.dates)
    assert len({d.fingerprint for d in (first, second, full)}) == 3
    for year, data in [(2024, first), (2025, second)]:
        assert (data.dates.year == year).all()
        assert data.panel["close"].equals(full.panel.loc[data.panel.index, "close"])
        returns = data.panel["return"].unstack()
        assert returns.iloc[0].isna().all() and returns.iloc[1].notna().all()
        # Buy at the next open, sell ten days later. No 2025 price may label 2024.
        labels = label_matrix(data.panel, 10)
        assert np.isfinite(labels[-12]).all() and np.isnan(labels[-11:]).all()


@pytest.fixture
def pair_js(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is optional for the Python engine")
    (tmp_path / "package.json").write_text('{"type":"module"}', encoding="utf-8")
    for name in ("dom.js", "explain.js", "pair.js"):
        shutil.copyfile(ROOT / "web" / name, tmp_path / name)

    def run(body, payload):
        script = """
            import { readFileSync } from 'node:fs';
            import { pairPlans, isPair } from './pair.js';
            const data = JSON.parse(readFileSync(0, 'utf8'));
        """ + body
        result = subprocess.run(
            [node, "--input-type=module", "-e", script], cwd=tmp_path, encoding="utf-8",
            input=json.dumps(payload), capture_output=True, timeout=30,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    return run


def finish(service, plan):
    record = service.call("start", {"plan": plan})
    for _ in plan["candidates"]:
        assert record.get("status") == "running", record.get("error")
        record = service.call("step", {"run_id": record["run_id"]})
    assert record.get("status") == "done", record.get("error")
    return record


def candidates(rows):
    return [(r["name"], r["formula"], r["role"], r["controls"]) for r in rows]


@pytest.mark.parametrize(("origin", "outcome", "horizon", "lookback"), [
    ("plan", "higher", 10, 10), ("run", "lower", 1, 20),
])
def test_pair_from_confirmed_plan_or_completed_run(service, pair_js, origin, outcome, horizon, lookback):
    answers = {"outcome": outcome, "horizon": horizon, "lookback": lookback, "volume_base": 10}
    plan = service.call("plan", {"dataset": "cn30", "question": QUESTION, "answers": answers})
    assert plan["status"] == "ready"
    # A rejected candidate must remain visible on both sides of the comparison.
    plan["candidates"].append({"name": "future", "formula": "ts_delay(close, -1)",
                               "role": "candidate", "controls": {}})
    source = plan if origin == "plan" else finish(service, plan)
    yearly = pair_js("console.log(JSON.stringify(pairPlans(data)));", source)
    assert [item["dataset"] for item in yearly] == ["cn30-2024", "cn30-2025"]
    assert yearly[0]["parent_run_id"] == source.get("run_id")
    runs = []
    for item in yearly:
        assert item["choices"] == source["choices"] and item["hypothesis"] == source["hypothesis"]
        assert candidates(item["candidates"]) == candidates(plan["candidates"])
        if runs:
            item["parent_run_id"] = runs[0]["run_id"]  # Known only when the first run has started.
        finished = finish(service, item)
        record = service.call("get", {"run_id": finished["run_id"]})
        runs.append(record)
        assert record["dataset"]["id"] == item["dataset"]
        assert record["answers"] == {**answers, "neutral": "none"} and record["spec"]["horizon"] == horizon
        assert candidates(record["results"]) == candidates(plan["candidates"])
        assert all(r["direction"] == (1 if outcome == "higher" else -1) for r in record["results"])
        assert all("reused_from" not in r for r in record["results"])
        rows = {r["name"]: r for r in record["results"]}
        assert rows["future"]["status"] == "illegal"
        assert rows["price_only"]["status"] == rows["volume_only"]["status"] == "control"
        joint = rows["joint"]
        assert {i["without"] for i in joint["in_sample"]["increments"]} == set(joint["controls"])
        for row in (joint, rows["price_only"]):
            assert row["warmup_days"] == lookback
            assert row["daily_rank_ic"][:lookback] == [None] * lookback
            assert row["daily_rank_ic"][lookback] is not None

    matches = pair_js("""
        const [a, b] = data;
        const change = fields => isPair(a, {...b, ...fields});
        const row = fields => change({results: [{...b.results[0], ...fields}, ...b.results.slice(1)]});
        console.log(JSON.stringify({
            valid: isPair(a, b), reversed: isPair(b, a), incomplete: change({status: 'running'}),
            unrelated: change({parent_run_id: null}), sameYear: change({dataset: a.dataset}),
            question: change({question: 'changed'}), horizon: change({spec: {...b.spec, horizon: 20}}),
            outcome: change({answers: {...b.answers, outcome: a.answers.outcome === 'higher' ? 'lower' : 'higher'}}),
            direction: row({direction: -b.results[0].direction}), missingControls: row({controls: {}}),
            differentRole: row({role: 'control'}), differentFormula: row({formula: 'close'}),
            missingCandidate: change({results: b.results.slice(0, -1)})
        }));
    """, runs)
    assert matches.pop("valid") is True
    assert not any(matches.values()), matches
