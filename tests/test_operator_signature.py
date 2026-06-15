from alpha_agent.dsl.operator_registry import get_operator, list_operators
from alpha_agent.dsl.validator import validate_formula


def test_registry_loads_required_operator_metadata():
    spec = get_operator("ts_delta")
    assert spec is not None
    assert spec.implemented
    assert get_operator("delta").name == "ts_delta"
    assert any(item.name == "trade_when" and not item.implemented for item in list_operators())


def test_signature_error_rejected():
    result = validate_formula("ts_delta(close)")
    assert not result["ok"]
    assert result["error_type"] == "signature"


def test_metadata_only_operator_rejected():
    result = validate_formula("trade_when(greater(close, open), close, less(close, open))")
    assert not result["ok"]
    assert result["error_type"] == "unsupported_operator"
