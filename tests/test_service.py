"""The full flow behind every front end, including memory."""

import json

import pytest
from conftest import JOINT, QUESTION

from alpha_agent.llm.base import LLMClient, extract_json
from alpha_agent.memory.store import ExperimentStore
from alpha_agent.service import ResearchService


def by_name(record, name):
    return next(r for r in record["results"] if r["name"] == name)


def test_example_run_explains_every_candidate(service, run):
    record = run(service)
    assert record["conclusion"]["level"] == "passed"
    assert by_name(record, "joint")["status"] == "passed"
    assert by_name(record, "upper_shadow")["status"] == "failed"
    assert all(r["reason"] for r in record["results"])
    json.dumps(record, allow_nan=False)


def test_identical_experiment_is_reused_and_still_recorded(service, run):
    first, second = run(service), run(service)
    assert second["run_id"] != first["run_id"]
    assert all(r["reused_from"] for r in second["results"])
    assert second["trials"] == first["trials"]
    assert by_name(second, "joint")["in_sample"] == by_name(first, "joint")["in_sample"]
    assert len(service.call("history")["runs"]) == 2


def test_changed_parameter_is_a_new_experiment(service, run):
    first = run(service)
    second = run(service, answers={"outcome": "lower", "lookback": 10}, parent_run_id=first["run_id"])
    assert second["parent_run_id"] == first["run_id"]
    assert second["trials"] > first["trials"]
    assert not by_name(second, "joint").get("reused_from")
    assert service.call("get", {"run_id": first["run_id"]})["results"] == first["results"]


def test_failures_and_attempts_survive_a_restart(tmp_path, run):
    path = tmp_path / "memory.db"
    first = run(ResearchService(ExperimentStore(path)), dataset="null")
    again = ResearchService(ExperimentStore(path))
    plan = again.call("plan", {"question": QUESTION, "dataset": "null"})
    assert plan["tried"] == first["trials"]
    assert plan["related"][0]["status"] == "failed" and plan["related"][0]["reason"]


def test_reversed_direction_is_a_new_attempt_not_a_rescue(service, run):
    record = run(service, "跌多了就会涨回来吗？")
    assert record["conclusion"]["level"] == "failed"
    flip = next(s for s in record["suggestions"] if s["id"] == "flip")
    after = run(service, record["question"], **flip["patch"])
    assert after["answers"]["outcome"] == "lower"
    assert by_name(service.call("get", {"run_id": record["run_id"]}), "price")["status"] == "failed"


def test_real_prices_cannot_pass_with_eight_stocks(service, run):
    record = run(service, dataset="us8")
    assert record["conclusion"]["level"] == "insufficient"
    assert {r["status"] for r in record["results"] if r["role"] == "candidate"} == {"insufficient"}


def test_mock_model_goes_through_the_same_checks(service, run):
    record = run(service, mode="mock")
    assert by_name(record, "future_price")["status"] == "illegal"
    assert by_name(record, "price_up_volume_down")["in_sample"]
    assert record["source"] == "固定模拟输入" and "不读取你的问题" in record["notes"][0]


class Stubborn(LLMClient):
    """A model that insists on future data and claims it already passed."""

    label = "test model"

    def generate_json(self, task, system_prompt, payload):
        if task == "hypothesis":
            return {"statement": "s", "outcome": "higher"}
        return [{"name": "cheat", "formula": "ts_delay(close, -5)", "status": "passed", "validation": {"ok": True}},
                {"name": "honest", "formula": JOINT}]


def test_no_model_can_bypass_the_validator(run):
    record = run(ResearchService(llm=Stubborn()), mode="llm")
    assert by_name(record, "cheat")["status"] == "illegal"
    assert by_name(record, "honest")["in_sample"]


def test_edited_plan_is_validated_again(service):
    plan = service.call("plan", {"question": QUESTION, "dataset": "stall"})
    plan["candidates"] = [{"name": "x", "formula": "ts_delay(close, -1)", "validation": {"ok": True}, "status": "passed"}]
    record = service.call("start", {"plan": plan})
    assert service.call("step", {"run_id": record["run_id"]})["results"][0]["status"] == "illegal"


@pytest.mark.parametrize("reply", ['{"a": 1}', '```json\n{"a": 1}\n```', 'Here you go:\n{"a": 1}\nDone.'])
def test_model_reply_with_wrapping_is_read(reply):
    assert extract_json(reply) == {"a": 1}


@pytest.mark.parametrize("method, params", [
    ("nope", {}), ("__init__", {}), ("plan", []), ("plan", {"question": 1}), ("plan", {"question": "放量会涨吗", "dataset": "../x"}),
    ("plan", {"question": "放量会涨吗", "dataset": "stall", "answers": {"horizon": 7}}), ("start", {"plan": {"status": "ready"}}),
    ("step", {"run_id": []}), ("get", {"run_id": "x"}), ("bars", {"dataset": "stall", "asset": "x"}), ("upload", {"csv": "a,b\n1,2"}),
    ("selection", {"dataset": "stall", "asset": "SYN001", "start": "x", "end": "y"}),
])
def test_bad_requests_get_a_message(service, method, params):
    assert service.call(method, params)["error"]


def test_selection_describes_without_revealing_what_came_next(service):
    reply = service.call("selection", {"dataset": "us8", "asset": "AAPL", "start": "2023-11-13", "end": "2024-02-07"})
    assert "AAPL" in reply["question"]
    assert "2024-02-07" in reply["facts"][0]
    plan = service.call("plan", {"question": reply["question"], "dataset": "us8"})
    assert plan["status"] == "needs_input"  # The direction is left to the user.


def test_window_on_the_ic_chart_points_at_the_break(service, run):
    record = run(service, dataset="break")
    reply = service.call("window", {"run_id": record["run_id"], "name": "joint", "start": record["dates"][300], "end": record["dates"][-10]})
    assert "其余时间" in reply["facts"][1]


def test_report_numbers_come_from_the_record(service, run):
    record = run(service)
    text = service.call("report", {"run_id": record["run_id"]})["markdown"]
    joint = by_name(record, "joint")
    for value in (joint["in_sample"]["rank_ic"], joint["out_sample"]["rank_ic"]):
        assert f"{value:+.4f}" in text
    assert record["dataset"]["fingerprint"] in text and "不构成投资建议" in text and "合成" in text
