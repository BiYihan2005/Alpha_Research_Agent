"""The question must never be answered the wrong way round."""

import pytest

from alpha_agent.research.intent import parse_question
from alpha_agent.research.planner import PlanError, RulePlanner
from alpha_agent.service import ResearchService

READ = [
    ("放量但涨不动的股票，未来 5 日会跑输吗？", "surge", "weak", "lower"),
    ("跌多了就会涨回来吗？", None, "down", "higher"),
    ("涨得多的股票会继续涨吗", None, "up", "higher"),
    ("放量下跌之后会不会继续跌", "surge", "down", "lower"),
    ("换手率上升但股价没怎么涨，后续会走弱吗", "surge", "weak", "lower"),
    ("成交量不断萎缩，股价横盘，未来10日会上涨吗", "shrink", "weak", "higher"),
]


@pytest.mark.parametrize("question, volume, price, outcome", READ)
def test_reads_condition_and_direction(question, volume, price, outcome):
    got = parse_question(question)
    assert (got["volume"], got["price"], got["outcome"]) == (volume, price, outcome)


@pytest.mark.parametrize("question", ["跌多了不会反弹吧", "涨得多的股票不会继续涨吧", "跌多了之后怎么样"])
def test_unclear_direction_is_asked_not_guessed(question):
    plan = RulePlanner().plan(question, {})
    assert plan["status"] == "needs_input"
    assert plan["candidates"] == []


@pytest.mark.parametrize("question", ["成交量没有放大但股价上涨，之后会回落吗", "没有下跌的股票之后会涨吗", "大盘会涨吗", "今天买什么股票好"])
def test_unreadable_condition_is_refused(question):
    with pytest.raises(PlanError):
        RulePlanner().plan(question, {})


def test_both_conditions_reach_the_formula():
    # The earlier web demo kept the price condition and dropped the volume one without saying so.
    plan = RulePlanner().plan("短期交易量突然增加而股价上涨乏力时，未来五日收益是否可能反转？", {})
    assert "volume" in plan["candidates"][0]["formula"] and "close" in plan["candidates"][0]["formula"]
    assert plan["horizon"] == 5


def test_condition_without_data_is_reported():
    assert "创新高" in RulePlanner().plan("放量创新高的股票会继续涨吗", {})["notes"][0]


@pytest.mark.parametrize("feature", ["跌幅较大", "涨幅较大", "波动较小", "波动较大", "放量滞涨", "放量上涨", "放量下跌", "缩量上涨", "缩量下跌"])
def test_the_sentence_means_the_same_for_coins(feature):
    """The page writes 币种 instead of 股票 when crypto prices are chosen."""
    plans = [ResearchService().call("plan", {"question": f"过去 10 日{feature}的{noun}，未来 20 日会跑输其他{noun}吗？", "dataset": "cn30"}) for noun in ("股票", "币种")]
    stock, coin = [(p["status"], p["horizon"], p["choices"], [c["formula"] for c in p["candidates"]]) for p in plans]
    assert stock[:2] == ("ready", 20) and stock == coin
