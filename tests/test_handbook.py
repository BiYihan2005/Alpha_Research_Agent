"""The reference page must describe exactly what the engine accepts."""

from alpha_agent.dsl.operator_registry import list_operators
from alpha_agent.dsl.validator import validate_formula
from alpha_agent.research.handbook import CATEGORIES, EXAMPLES, FIELDS, OPERATORS, handbook


def test_every_operator_has_one_plain_description():
    specs = list_operators(implemented=True)
    assert {s.name for s in specs} == set(OPERATORS)
    assert {s.category for s in specs} == {c[0] for c in CATEGORIES}


def test_every_field_and_example_is_accepted():
    for name, *_ in FIELDS:
        assert validate_formula(f"rank({name})")["ok"], name
    for _, title, formula, *_ in EXAMPLES:
        assert validate_formula(formula)["ok"], title


def test_example_questions_become_a_plan_in_the_stated_direction(service):
    for example in handbook()["examples"]:
        if not example["question"]:
            continue
        plan = service.call("plan", {"question": example["question"], "dataset": "cn30"})
        assert plan["status"] == "ready", example["title"]
        want = 1 if "跑赢" in example["question"] else -1
        assert {c["direction"] for c in plan["candidates"] if c["role"] == "candidate"} == {want}


def test_examples_without_a_question_run_as_manual_formulas(service):
    for example in handbook()["examples"]:
        if example["question"]:
            continue
        plan = service.call("plan", {"question": example["title"], "dataset": "cn30", "formula": example["formula"]})
        assert plan["status"] == "needs_input" and plan["choices"][0]["key"] == "outcome", example["title"]
