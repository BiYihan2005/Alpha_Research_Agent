from datetime import datetime, timedelta

from alpha_agent.inspiration.user_idea import idea_from_user_text


def test_user_idea_mock_generates_idea_card():
    card = idea_from_user_text("我觉得放量滞涨可能代表资金出货。")
    assert card.source_type == "user"
    assert "close" in card.variables
    assert card.candidate_formula_templates
    assert datetime.fromisoformat(card.created_at).utcoffset() == timedelta(0)
