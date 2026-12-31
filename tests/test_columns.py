"""Files as people have them: other headers, codes, dates, encodings of the same thing."""

import numpy as np
import pandas as pd
import pytest

from alpha_agent.datasets.columns import TableError, align, apply, code_key, field_name, inspect
from alpha_agent.dsl.validator import validate_formula


def posts_csv(service, header="交易日期,证券代码,发帖数,正面帖子数,负面帖子数"):
    """Posts for every built-in share, dated by calendar day and coded without a suffix."""
    base = service.load("cn30")
    days = pd.date_range(base.dates[0], base.dates[-1])
    rows = [f"{d:%Y%m%d},{a[:6]},{10 + (i * d.day) % 23},{4 + i % 3},{2 + i % 5}" for d in days for i, a in enumerate(base.assets)]
    return "\n".join([header, *rows])


def test_database_export_is_recognised():
    found = inspect("Stkcd,Trddt,Opnprc,Hiprc,Loprc,Clsprc,Dnshrtrd,Turnover rate\n证券代码,交易日期,开盘,最高,最低,收盘,股数,换手\n1,2024/1/2,1,2,1,2,100,0.5\n")
    assert found["kind"] == "prices" and not found["missing"]
    assert [c["target"] for c in found["columns"]][:2] == ["asset", "date"]
    assert found["columns"][-1]["field"] == "turnover_rate"


def test_codes_dates_and_title_rows_are_cleaned():
    rows, extra, checks = apply("Stkcd,Trddt,换手率(%)\n证券代码,交易日期,%\n1,20240102,\"1,200\"\n600519,20240102,--\n",
                                {"Stkcd": "asset", "Trddt": "date", "换手率(%)": "custom"})
    assert rows["asset"].tolist() == ["000001", "600519"] and rows["date"].dt.year.tolist() == [2024, 2024]
    name = next(iter(extra))
    assert rows[name].iloc[0] == 1200 and np.isnan(rows[name].iloc[1])
    assert "1 个非数字值" in checks[0]["detail"] and validate_formula(f"rank({name})", extra)["ok"]


def test_a_bad_row_is_named():
    with pytest.raises(TableError, match="第 5 行"):
        apply("date,asset,x\n2024-01-02,A,1\n2024-01-03,A,1\n2024-01-04,A,1\nabc,A,1\n", None)


@pytest.mark.parametrize("header", ["close", "rank", "class", "return", "2024", "", "a b", "__import__('os')"])
def test_a_header_never_shadows_the_language(header):
    name = field_name(header)
    assert name.isidentifier() and name not in {"close", "rank", "class", "return"}
    assert validate_formula(f"rank({name})", [name])["ok"]


def test_share_codes_in_every_usual_spelling():
    assert {code_key(c) for c in ("600519", "600519.SH", "sh600519", "SH.600519", "600519.XSHG")} == {"600519"}


def test_weekend_records_wait_for_the_next_trading_day():
    calendar = pd.DatetimeIndex(["2024-01-05", "2024-01-08", "2024-01-09"])  # Friday, Monday, Tuesday
    rows = pd.DataFrame({"date": pd.to_datetime(["2024-01-05", "2024-01-06", "2024-01-07", "2024-01-09"]), "asset": "A", "x": [1.0, 2, 3, 7]})
    counts, found = align(rows, calendar, ["A", "B"], counts=True)
    assert counts["x"].xs("A", level="asset").tolist() == [1, 5, 7] and found["moved"] == 2
    assert counts["x"].xs("B", level="asset").isna().all()
    levels, _ = align(rows.iloc[:3], calendar, ["A"], counts=False)
    assert levels["x"].tolist() == [1, 3, 3]


def test_an_extra_file_joins_built_in_prices(service):
    reply = service.call("attach", {"csv": posts_csv(service), "name": "posts", "dataset": "cn30"})
    assert reply["id"] == "user-cn30" and set(reply["extra"]) == {"posts", "positive", "negative"}
    assert "匹配 30 / 30" in reply["checks"][-1]["detail"] and reply["checks"][-1]["status"] == "pass"
    assert reply["fingerprint"] != service.load("cn30").fingerprint and not service.load("cn30").extra
    plan = service.call("plan", {"question": "发帖数突增的股票，未来第 6 至 20 日会跑输吗？", "dataset": "user-cn30", "answers": {"outcome": "lower"},
                                 "formula": "log(ts_sum(posts, 5)) - log(ts_median(posts, 40))"})
    assert plan["status"] == "ready" and (plan["skip"], plan["horizon"]) == (5, 20)
    record = service.call("start", {"plan": plan})
    record = service.call("step", {"run_id": record["run_id"]})
    assert record["status"] == "done" and record["results"][0]["status"] not in ("illegal", "compute_failed"), record["results"][0].get("error")
    assert "第 6–20 个交易日" in service.call("report", {"run_id": record["run_id"]})["markdown"]


def test_files_that_cannot_match_are_refused(service):
    body = "date,asset,posts\n2024-01-02,AAPL,5\n"
    assert "没有一只对得上" in service.call("attach", {"csv": body, "dataset": "cn30"})["error"]
    assert "没有重叠" in service.call("attach", {"csv": body.replace("AAPL", "600000").replace("2024", "2030"), "dataset": "cn30"})["error"]


def test_custom_fields_stay_with_their_dataset(service):
    assert not service.call("validate", {"formula": "rank(posts)", "dataset": "cn30"})["ok"]
    service.call("attach", {"csv": posts_csv(service), "dataset": "cn30"})
    assert service.call("validate", {"formula": "rank(posts)", "dataset": "user-cn30"})["ok"]


def test_price_file_with_text_and_custom_columns(service):
    rows = service.load("cn30").panel.reset_index()[["date", "asset", "open", "high", "low", "close", "volume"]].assign(name="示例", pe=12.5)
    reply = service.call("upload", {"csv": rows.to_csv(index=False), "name": "mine"})
    assert reply["extra"] == {"pe": "pe"} and reply["assets"] == 30
