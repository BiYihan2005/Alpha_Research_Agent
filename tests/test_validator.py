"""Nothing illegal may reach the interpreter."""

import time

import pytest

from alpha_agent.dsl.parser import canonical_formula, evaluate_formula
from alpha_agent.dsl.validator import validate_formula

ILLEGAL = [
    ("ts_delay(close, -5)", "look_ahead"),            # accepted by v0.1, RankIC 1.0
    ("ts_delta(close, -5)", "look_ahead"),
    ("rank(ret_fwd_5d)", None),
    ("close * 9**9**9", None),                        # froze v0.1
    ("ts_mean(close, 2.5)", "window"),
    ("ts_mean(close, '5')", None),
    ("ts_mean(close, 100000)", "window"),
    ("ts_mean(close, window=5)", None),
    ("ts_delta(close)", "signature"),
    ("rank(rank)", None),
    ("1 + 1", None),
    ("rank(secret_field)", "unknown_field"),
    ("magic(close)", "unknown_operator"),
    ("trade_when(greater(close, open), close, less(close, open))", "unsupported_operator"),
    ("__import__('os').system('echo bad')", None),
    ("close.__class__", None),
    ("(lambda: close)()", None),
    ("[close for close in open]", None),
    ("rank(" * 30 + "close" + ")" * 30, "too_complex"),
    ("+".join(["close"] * 200), "too_complex"),
    ("", "syntax"),
    ("rank(close", "syntax"),
]


@pytest.mark.parametrize("formula, kind", ILLEGAL)
def test_illegal_formula_is_rejected_quickly(formula, kind):
    began = time.perf_counter()
    result = validate_formula(formula)
    assert time.perf_counter() - began < 0.5
    assert not result["ok"]
    assert result["error"]
    if kind:
        assert result["error_type"] == kind
    with pytest.raises(ValueError):  # The interpreter validates again on its own.
        evaluate_formula(formula, None)


def test_legal_formula_lists_what_it_uses():
    result = validate_formula("rank(volume / ts_mean(volume, 20)) - rank(ts_delta(close, 5))")
    assert result["ok"]
    assert set(result["used_variables"]) == {"volume", "close"}
    assert {"rank", "ts_mean", "ts_delta"} <= set(result["used_operators"])


def test_equivalent_spelling_has_one_canonical_form():
    assert canonical_formula("rank(close)*rank(volume)") == canonical_formula("rank(volume) * rank( close )")
    assert canonical_formula("delta(close, 5)") == canonical_formula("ts_delta(close, 5)")
    assert canonical_formula("close - open") != canonical_formula("open - close")
