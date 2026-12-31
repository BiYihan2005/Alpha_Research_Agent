"""Neutralisation and Fama-MacBeth, checked against ordinary regressions and planted answers."""

import json

import numpy as np
import pandas as pd
import pytest

from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.scenarios import simulate
from alpha_agent.evaluation import metrics as m
from alpha_agent.evaluation.protocol import ComputeError, EvalSpec, evaluate, factor_values
from alpha_agent.evaluation.regression import exposures, fama_macbeth, neutralise, standard
from alpha_agent.memory.store import ExperimentStore
from alpha_agent.service import ResearchService

RNG = np.random.default_rng(3)
DAYS, SHARES = 60, 50
SIZE = np.tile(RNG.normal(10, 1, SHARES), (DAYS, 1))
INDUSTRY = np.tile(np.arange(SHARES) % 5, (DAYS, 1))
KNOWN = {"size": SIZE, "industry": INDUSTRY}


def ols(y, x):
    return np.linalg.lstsq(x, y, rcond=None)[0]


@pytest.mark.parametrize("kinds", [("industry",), ("size",), ("industry", "size")])
def test_residual_equals_a_regression_with_dummies(kinds):
    factor = RNG.normal(size=(DAYS, SHARES))
    factor[:, 7] = np.nan
    out = neutralise(factor, KNOWN, kinds)
    ok = np.isfinite(factor[0])
    dummies = (INDUSTRY[0, ok][:, None] == np.arange(5)).astype(float) if "industry" in kinds else np.ones((ok.sum(), 1))
    design = np.column_stack([dummies] + ([SIZE[0, ok]] if "size" in kinds else []))
    ranks = m.rank_rows(factor)[0, ok]
    assert np.allclose(out[0, ok], ranks - design @ ols(ranks, design)) and np.isnan(out[0, 7])


def test_a_factor_that_is_only_size_or_industry_disappears():
    size_rank = m.rank_rows(SIZE)
    assert np.nanmax(np.abs(neutralise(INDUSTRY + 0.0, KNOWN, ("industry",)))) < 1e-9
    left = neutralise(SIZE, KNOWN, ("size",))
    assert np.nanstd(left) < 0.4 * np.nanstd(size_rank)
    assert abs(np.corrcoef(left[0], SIZE[0])[0, 1]) < 1e-9


def test_days_without_enough_shares_have_no_value():
    factor = RNG.normal(size=(DAYS, SHARES))
    factor[3, 14:] = np.nan  # 14 shares in five industries leave fewer than ten spare observations.
    out = neutralise(factor, KNOWN, ("industry",))
    assert np.isnan(out[3]).all() and np.isfinite(out[4]).all()


def test_fama_macbeth_recovers_planted_premia():
    signal, noise = RNG.normal(size=(DAYS, SHARES)), RNG.normal(0, 0.01, (DAYS, SHARES))
    label = 0.02 * signal + 0.03 * (SIZE - 10) + 0.05 * INDUSTRY + noise
    found = fama_macbeth(label, {"因子": signal, "对数市值": SIZE}, 5, INDUSTRY)
    beta, size = found["rows"]
    assert beta["coefficient"] == pytest.approx(0.02 * np.mean([standard_ratio(s) for s in signal]), rel=0.05) and beta["t"] > 10 and beta["p"] < 1e-6
    assert size["coefficient"] == pytest.approx(0.03 * SIZE[0].std(), rel=0.1)
    assert found["days"] == DAYS and found["assets"] == SHARES and found["industry"] and 0.9 < found["r2"] <= 1


def standard_ratio(day):
    """How much one standard unit is worth after clipping."""
    return np.polyfit(standard(day), day, 1)[0]


def test_fama_macbeth_matches_plain_regressions():
    x, y = RNG.normal(size=(DAYS, SHARES)), RNG.normal(size=(DAYS, SHARES))
    slopes = np.array([ols(b, np.column_stack([np.ones(SHARES), standard(a)]))[1] for a, b in zip(x, y)])
    row = fama_macbeth(y, {"因子": x}, 5)["rows"][0]
    assert row["coefficient"] == pytest.approx(slopes.mean()) and row["t"] == pytest.approx(m.newey_west_t(slopes, 5))


def test_fama_macbeth_refuses_what_it_cannot_separate():
    x, y = RNG.normal(size=(DAYS, SHARES)), RNG.normal(size=(DAYS, SHARES))
    assert fama_macbeth(y, {"a": x, "b": 2 * x}, 5) is None  # The same variable twice.
    assert fama_macbeth(y[:, :8], {"a": x[:, :8]}, 5) is None  # Too few shares.


# -- in a run ----------------------------------------------------------------
@pytest.fixture(scope="module")
def panel():
    return load_ohlcv_csv(simulate("stall"))


def test_default_run_is_unchanged_by_the_option(panel):
    spec = EvalSpec()
    assert "neutral" not in spec.to_dict() and EvalSpec(neutral=("industry",)).to_dict()["neutral"] == ["industry"]
    assert set(exposures(panel)) == {"industry"}
    with pytest.raises(ValueError):
        EvalSpec(neutral=("size", "industry"))
    with pytest.raises(ComputeError, match="市值"):
        factor_values("rank(volume)", panel, EvalSpec(neutral=("size",)))


def test_neutral_values_do_not_read_the_future(panel):
    spec = EvalSpec(neutral=("industry",))
    late = panel.index.get_level_values("date") > panel.index.levels[0][300]
    changed = panel.copy()
    changed.loc[late, "volume"] *= 3
    a, b = (factor_values("rank(volume)", p, spec)[0][:301] for p in (panel, changed))
    assert np.array_equal(a, b, equal_nan=True)


@pytest.fixture
def service():
    return ResearchService(ExperimentStore(":memory:"))


def finish(service, plan):
    record = service.call("start", {"plan": plan})
    while record.get("status") == "running":
        record = service.call("step", {"run_id": record["run_id"]})
    return record


def test_option_travels_from_plan_to_report_and_counts_as_an_attempt(service):
    ask = {"question": "放量但涨不动的股票，未来 5 日会跑输吗？", "dataset": "stall"}
    plain = finish(service, service.call("plan", ask))
    plan = service.call("plan", {**ask, "answers": {"neutral": "industry"}})
    pick = next(c for c in plan["choices"] if c["key"] == "neutral")
    assert pick["selected"] == "industry" and [o["value"] for o in pick["options"]] == ["none", "industry"]  # No market value in this data.
    record = finish(service, plan)
    assert record["spec"]["neutral"] == ["industry"] and "neutral" not in plain["spec"]
    assert record["trials"] == 2 * plain["trials"]
    a, b = plain["results"][0], record["results"][0]
    assert not b.get("reused_from") and a["in_sample"]["rank_ic"] != b["in_sample"]["rank_ic"]
    model = b["regression"]["in_sample"]
    assert [r["name"] for r in model[0]["rows"]] == ["因子"] and model[1]["industry"] and len(model[1]["rows"]) == 3
    text = service.call("report", {"run_id": record["run_id"]})["markdown"]
    assert "Fama-MacBeth" in text and "组合回测" in text and "行业中性化" in text
    json.dumps(record, allow_nan=False)


def test_unknown_or_unsupported_choice(service):
    ask = {"question": "跌幅较大的股票，未来 5 日会跑赢吗？", "dataset": "cn30"}
    assert "error" in service.call("plan", {**ask, "answers": {"neutral": "beta"}})
    pick = service.call("plan", {**ask, "answers": {"neutral": "both"}})["choices"][-1]
    assert pick["selected"] == "none" and len(pick["options"]) == 1 and "Tushare" in pick["why"]


def test_market_value_and_industry_can_be_attached(service):
    base = service.load("cn30")
    rows = "\n".join(f"2024-01-01,{a[:6]},{(i + 1) * 1e9},{'甲乙丙'[i % 3]}" for i, a in enumerate(base.assets))
    reply = service.call("attach", {"csv": f"日期,代码,总市值,行业\n{rows}", "dataset": "cn30", "how": "sum"})
    assert reply["extra"] == {} and {"market_cap", "industry"} <= set(reply["fields"])
    data = service.load("user-cn30")
    assert data.fingerprint != base.fingerprint
    assert (data.panel["market_cap"].groupby("asset").nunique() == 1).all() and data.panel["industry"].notna().all()  # Carried forward, never summed.
    plan = service.call("plan", {"question": "跌幅较大的股票，未来 5 日会跑赢吗？", "dataset": "user-cn30", "answers": {"neutral": "both"}})
    record = finish(service, plan)
    assert record["results"][0]["in_sample"] and record["results"][0]["regression"]["in_sample"][1]["rows"][-1]["name"] == "对数市值"
