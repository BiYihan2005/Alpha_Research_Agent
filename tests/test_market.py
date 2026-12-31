"""Each market data service, checked against the reply format in its own documentation."""

import json
from datetime import date
from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest

from alpha_agent.datasets import market
from alpha_agent.memory.store import ExperimentStore
from alpha_agent.service import ResearchService

KEY = "test-key-THAT-MUST-NOT-LEAK-0123456789"
START, END = date(2026, 12, 1), date(2026, 12, 9)


@pytest.fixture
def web(monkeypatch):
    """Answers with whatever ``web.reply`` holds and keeps the requests."""

    class Web:
        reply, sent = (200, ""), []

    fake = Web()
    fake.sent = []

    def request(method, url, headers=None, body=None, timeout=30):
        fake.sent.append((method, url, headers or {}, body))
        status, content = fake.reply(url, body) if callable(fake.reply) else fake.reply
        return status, content if isinstance(content, str) else json.dumps(content)

    monkeypatch.setattr(market.net, "request", request)
    monkeypatch.setattr(market, "today", lambda: date(2026, 12, 30))
    return fake


def test_binance(web):
    web.reply = 200, [[1764547200000 + 365 * 86400000, "10.0", "12.0", "9.0", "11.0", "100.0", 0, "1050.0", 5, "0", "0", "0"]]
    row = market.fetch("binance", "BTCUSDT", START, END, "").iloc[0]
    query = parse_qs(urlparse(web.sent[0][1]).query)
    assert query["symbol"] == ["BTCUSDT"] and query["interval"] == ["1d"] and query["limit"] == ["1000"]
    assert (f"{row.date:%Y-%m-%d}", row.close, row.volume, row.vwap) == ("2026-12-01", 11.0, 100.0, 10.5)


def test_binance_asks_again_after_a_full_page(web):
    first = market.millis(date(2023, 1, 1))
    bars = [[first + i * 86400000, "1", "1", "1", "1", "1", 0, "1"] for i in range(1400)]
    web.reply = lambda url, _: (200, [b for b in bars if b[0] >= int(parse_qs(urlparse(url).query)["startTime"][0])][:1000])
    assert len(market.fetch("binance", "BTCUSDT", date(2023, 1, 1), END, "")) == 1400
    assert len(web.sent) == 2


def test_twelvedata(web):
    web.reply = 200, {"meta": {}, "values": [{"datetime": "2026-12-01", "open": "148.7", "high": "148.9", "low": "148.7", "close": "148.8", "volume": "624277"}], "status": "ok"}
    row = market.fetch("twelvedata", "AAPL", START, END, KEY).iloc[0]
    _, url, headers, _ = web.sent[0]
    assert headers == {"Authorization": f"apikey {KEY}"} and KEY not in url
    assert "adjust=all" in url and "interval=1day" in url
    assert (row.close, row.volume) == (148.8, 624277)
    web.reply = 200, {"code": 401, "message": f"bad {KEY}", "status": "error"}
    with pytest.raises(market.MarketError) as caught:
        market.fetch("twelvedata", "AAPL", START, END, KEY)
    assert caught.value.kind == "auth" and KEY not in str(caught.value)


@pytest.mark.parametrize("stamp", ["2026-12-04 00:00", "2026-12-07 21:00"])
def test_massive_dates_before_and_after_the_change(web, stamp):
    """Daily bars start at midnight New York time, or at 9 pm the evening before since 2026-12-07."""
    moment = pd.Timestamp(stamp, tz="America/New_York")
    web.reply = 200, {"status": "OK", "results": [{"t": moment.value // 10**6, "o": 74.0, "h": 75.1, "l": 73.8, "c": 75.0, "v": 1000, "vw": 74.6}]}
    row = market.fetch("massive", "BRK.B", START, END, KEY).iloc[0]
    assert f"{row.date:%Y-%m-%d}" == {"2026-12-04 00:00": "2026-12-04", "2026-12-07 21:00": "2026-12-08"}[stamp]
    _, url, headers, _ = web.sent[0]
    assert url.startswith("https://api.massive.com/v2/aggs/ticker/BRK.B/range/1/day/2026-12-01/2026-12-09?adjusted=true")
    assert headers == {"Authorization": f"Bearer {KEY}"} and KEY not in url


def test_fmp(web):
    web.reply = 200, [{"symbol": "AAPL", "date": "2026-12-07", "adjOpen": 348.84, "adjHigh": 352.16, "adjLow": 347.5, "adjClose": 352.17, "volume": 4955330}]
    row = market.fetch("fmp", "AAPL", START, END, KEY).iloc[0]
    assert web.sent[0][2] == {}  # A header would need a preliminary request, which this service refuses.
    assert row.high == 352.17  # One cent of rounding is repaired ...
    web.reply[1][0]["adjClose"] = 400
    assert market.fetch("fmp", "AAPL", START, END, KEY).iloc[0].high == 352.16  # ... a real contradiction is left for the data check.


def test_tushare_adjusts_prices_and_units(web):
    """Ten new shares for every ten held: the price halves, the holder loses nothing."""
    fields = ["trade_date", "open", "high", "low", "close", "pre_close", "vol", "amount"]
    web.reply = 200, {"code": 0, "msg": None, "data": {"fields": fields, "items": [
        ["20261202", 10.0, 10.5, 9.9, 10.2, 10.0, 200.0, 204.0], ["20261201", 19.0, 20.0, 19.0, 20.0, 19.5, 100.0, 195.0]]}}
    frame = market.fetch("tushare", "600519.SH", START, END, KEY).set_index("date")
    body = json.loads(web.sent[0][3])
    assert body["api_name"] == "daily" and body["token"] == KEY
    assert body["params"] == {"ts_code": "600519.SH", "start_date": "20261201", "end_date": "20261209"}
    assert frame.close.tolist() == [10.0, 10.2]
    assert frame.volume.tolist() == [20000, 20000]  # Lots of 100, restated in today's shares.
    assert frame.vwap.round(6).tolist() == [9.75, 10.2]
    assert (frame.amount - frame.vwap * frame.volume).abs().max() < 1e-6


@pytest.mark.parametrize("code, message, kind", [(40101, "token不对", "auth"), (40203, "每分钟最多访问50次", "wait"), (40203, "没有权限", "limit"), (50101, "x", "service")])
def test_tushare_errors(web, code, message, kind):
    web.reply = 200, {"code": code, "msg": message, "data": None}
    with pytest.raises(market.MarketError) as caught:
        market.fetch("tushare", "600519.SH", START, END, KEY)
    assert caught.value.kind == kind


def test_unfinished_day_is_dropped(web):
    web.reply = 200, [[market.millis(date(2026, 12, d)), "1", "1", "1", "1", "1", 0, "1"] for d in (28, 29, 30)]
    assert len(market.fetch("binance", "BTCUSDT", START, date(2026, 12, 31), "")) == 2


@pytest.mark.parametrize("reply", [(200, "<html>"), (200, [["x"]]), (200, {"a": 1}), (500, "x")])
@pytest.mark.parametrize("provider", list(market.PROVIDERS))
def test_nonsense_becomes_a_readable_error(web, provider, reply):
    web.reply = reply
    with pytest.raises(market.MarketError):
        market.fetch(provider, "AAPL", START, END, KEY)


@pytest.mark.parametrize("provider, typed, codes", [
    ("tushare", "600519，000001 830799\n300750.sz", ["600519.SH", "000001.SZ", "830799.BJ", "300750.SZ"]),
    ("binance", "btc, ETH-USDT sol/usdt BTCUSDT", ["BTCUSDT", "ETHUSDT", "SOLUSDT"]), ("massive", "aapl;brk.b", ["AAPL", "BRK.B"])])
def test_codes_as_people_type_them(provider, typed, codes):
    assert market.clean_symbols(provider, typed) == codes


@pytest.mark.parametrize("typed", ["", "AAPL", "AAPL MS?FT", " ".join(f"A{i}" for i in range(101))])
def test_unusable_codes(typed):
    with pytest.raises(market.MarketError):
        market.clean_symbols("massive", typed)


# -- whole downloads ---------------------------------------------------------
def bars(url, _body=None):
    """A year of made-up prices in Massive's format, different for each code."""
    code = url.split("/ticker/")[1].split("/")[0]
    rng = __import__("numpy").random.default_rng(sum(map(ord, code)))
    close = 100 * (1 + rng.normal(0, 0.02, 250)).cumprod()
    days = pd.bdate_range("2026-01-01", periods=250)
    return 200, {"results": [{"t": d.value // 10**6 + 5 * 3600000, "o": c, "h": c * 1.01, "l": c * 0.99, "c": c, "v": 1000 + i % 7} for i, (d, c) in enumerate(zip(days, close))]}


ASK = {"provider": "massive", "api_key": KEY, "symbols": " ".join(f"T{i}" for i in range(22)), "start": "2026-01-01", "end": "2026-12-29"}


@pytest.fixture
def unhurried(monkeypatch):
    monkeypatch.setitem(market.PROVIDERS["massive"], "per_minute", 1000)


def finish(service, ask):
    reply = service.call("market_start", ask)
    while reply.get("status") == "running":
        reply = service.call("market_step")
    return reply


def test_downloaded_prices_run_through_the_same_checks(web, unhurried, run, tmp_path):
    web.reply = lambda url, body: (404, "") if "/T3/" in url else bars(url)
    path = tmp_path / "memory.db"
    service = ResearchService(ExperimentStore(path))
    reply = finish(service, ASK)
    assert reply["dataset"]["assets"] == 21 and reply["failed"] == [{"symbol": "T3", "why": "没有找到这个代码。"}]
    record = run(service, question="跌多了会涨回来吗", dataset="api-massive")
    assert record["status"] == "done" and record["dataset"]["kind"] == "api"
    report = service.call("report", {"run_id": record["run_id"]})["markdown"]
    assert "massive.com/docs" in report
    exported = service.call("export", {"dataset": "api-massive"})
    again = service.call("upload", {"csv": exported["csv"], "name": "x"})
    assert (again["assets"], again["days"]) == (21, reply["dataset"]["days"])
    status = service.call("status")
    assert (status["datasets"][0]["start"], status["datasets"][0]["end"]) == (reply["dataset"]["start"], reply["dataset"]["end"])
    assert next(m for m in status["markets"] if m["id"] == "massive")["connected"]
    service.store.close()
    assert KEY not in json.dumps([reply, record, report, exported, status]) + path.read_bytes().decode("latin1")


def test_free_plan_limit_is_waited_for_not_hit(web):
    web.reply = bars
    service = ResearchService()
    service.call("market_start", ASK)
    waits = [service.call("market_step")["wait"] for _ in range(6)]
    assert waits[:5] == [0] * 5 and 55 <= waits[5] <= 61
    assert len(web.sent) == 5


def test_dropped_connection_is_tried_again_at_the_end(web, unhurried):
    seen = []

    def flaky(url, body):
        seen.append(url)
        return (0, "") if "/T5/" in url and sum("/T5/" in u for u in seen) <= 3 else bars(url)

    web.reply = flaky
    reply = finish(ResearchService(), ASK)
    assert reply["dataset"]["assets"] == 22 and reply["failed"] == []


def test_a_used_up_quota_keeps_what_was_fetched(web, unhurried):
    web.reply = lambda url, body: (429, "daily limit") if "/T20/" in url else bars(url)
    reply = finish(ResearchService(), ASK)
    assert reply["dataset"]["assets"] == 20 and [f["symbol"] for f in reply["failed"]] == ["T20", "T21"]


def test_a_rejected_key_is_forgotten(web, unhurried):
    service = ResearchService()
    service.market_keys["massive"] = "old"
    web.reply = 401, f"Unknown API Key {KEY}"
    error = finish(service, ASK)["error"]
    assert "无效" in error and KEY not in error and service.market_keys == {}


def test_browser_cannot_use_a_service_that_refuses_web_pages():
    service = ResearchService(runtime="浏览器内 Python")
    assert "本机版" in service.call("market_start", {**ASK, "provider": "tushare"})["error"]


@pytest.mark.parametrize("change", [{"provider": "x"}, {"api_key": ""}, {"api_key": "a b"}, {"start": "x"}, {"start": "2026-12-01"}, {"start": "1990-01-01"}])
def test_unusable_download_is_refused(web, change):
    assert ResearchService().call("market_start", {**ASK, **change})["error"]


def test_words_fit_the_market(web, monkeypatch):
    web.reply = 200, [[market.millis(date(2026, 1, 1)) + i * 86400000, "1", "1.1", "0.9", "1", str(i + 1), 0, "1"] for i in range(200)]
    service = ResearchService()
    finish(service, {"provider": "binance", "symbols": "BTC ETH", "start": "2026-01-01", "end": "2026-12-01"})
    plan = service.call("plan", {"question": "跌多了会涨回来吗", "dataset": "api-binance"})
    assert "币种" in plan["hypothesis"]["statement"] and "股票" not in json.dumps([plan["hypothesis"], plan["choices"], plan["candidates"]], ensure_ascii=False)


# -- index members, market value and industry ---------------------------------
def pro(url, body, *, points=2000, members=24):
    """Tushare Pro with made-up prices. Codes change between the two published member lists."""
    ask = json.loads(body)
    name, params = ask["api_name"], ask["params"]
    if points < 2000 and name != "daily":
        return 200, {"code": 40203, "msg": "抱歉，您没有接口访问权限", "data": None}
    days = [f"{d:%Y%m%d}" for d in pd.bdate_range("2026-01-01", periods=250)]
    if name == "index_weight":
        rows = [[f"{600000 + i}.SH", "20251128"] for i in range(members)] + [[f"{600001 + i}.SH", "20251231"] for i in range(members)]
    elif name == "stock_basic":
        rows = [[f"{600000 + i}.SH", "银行" if i % 2 else "钢铁"] for i in range(40)] if params["list_status"] == "L" else []
    elif name == "daily_basic":
        rows = [[d, 100.0 + int(params["ts_code"][:6]) % 7] for d in days]
    else:
        close = 10 * (1 + __import__("numpy").random.default_rng(int(params["ts_code"][:6])).normal(0, 0.02, len(days))).cumprod()
        full = dict(zip(["trade_date", "open", "high", "low", "close", "pre_close", "vol", "amount"], range(8)))
        assert set(ask["fields"].split(",")) == set(full)
        rows = [[d, c, c, c, c, p, 100.0, c * 10] for d, c, p in zip(days, close, [10.0, *close[:-1]])]
    return 200, {"code": 0, "msg": "", "data": {"fields": ask["fields"].split(","), "items": rows}}


def download(service, **more):
    reply = service.call("market_start", {"provider": "tushare", "api_key": KEY, "start": "2026-01-01", "end": "2026-12-29", **more})
    while reply.get("status") == "running":
        reply = service.call("market_step")
    return reply


def test_index_members_are_those_known_before_the_period(web):
    web.reply = pro
    service = ResearchService(ExperimentStore(":memory:"))
    reply = download(service, index="399300.SZ", extras=True)
    ask = json.loads(web.sent[0][3])
    assert ask["api_name"] == "index_weight" and ask["params"] == {"index_code": "399300.SZ", "start_date": "20251031", "end_date": "20260101"}
    assert reply["status"] == "done" and reply["total"] == 24
    data = service.load("api-tushare")
    assert data.assets[0] == "600001.SH" and data.assets[-1] == "600024.SH"  # The list of 31 December, not the older one.
    assert set(data.panel["industry"]) == {"银行", "钢铁"} and data.panel["market_cap"].min() >= 1_000_000  # Units of 10,000 yuan.
    assert "2025-12-31" in data.info["caution"] and "沪深 300" in data.info["name"] and "当前分类" in data.info["caution"]
    assert KEY not in json.dumps(service.call("dataset", {"dataset": "api-tushare"}), ensure_ascii=False)
    head = service.call("export", {"dataset": "api-tushare"})["csv"].partition("\n")[0]
    assert head.endswith("market_cap,industry")
    plan = service.call("plan", {"question": "跌幅较大的股票，未来 5 日会跑赢吗？", "dataset": "api-tushare"})
    assert [o["value"] for o in plan["choices"][-1]["options"]] == ["none", "industry", "size", "both"]


def test_without_the_points_prices_still_arrive(web):
    web.reply = lambda url, body: pro(url, body, points=120)
    service = ResearchService(ExperimentStore(":memory:"))
    reply = download(service, symbols=" ".join(str(600000 + i) for i in range(24)), extras=True)
    assert reply["status"] == "done" and "积分不足" in service.load("api-tushare").info["caution"]
    assert "2000 积分" in download(service, index="399300.SZ")["error"]


def test_rate_follows_what_the_account_must_have(web, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(market.time, "monotonic", lambda: clock[0])
    web.reply = lambda url, body: pro(url, body, members=300)
    job = market.Download("tushare", KEY, [], date(2026, 1, 1), date(2026, 12, 29), index="399300.SZ", extras=True)
    assert job.total == 300 and job.current == "指数成分"
    while job.step() == 0:
        clock[0] += 0.01
    assert 190 <= len(web.sent) <= 200
    plain = market.Download("tushare", KEY, ["600000.SH"], date(2026, 1, 1), date(2026, 12, 29))
    assert plain.limit == 50


def test_index_is_only_offered_where_it_exists(web):
    service = ResearchService(ExperimentStore(":memory:"))
    ask = {"api_key": KEY, "start": "2026-01-01", "end": "2026-12-29"}
    assert "error" in service.call("market_start", {**ask, "provider": "tushare", "index": "x"})
    assert "error" in service.call("market_start", {**ask, "provider": "massive", "index": "399300.SZ"})
    assert not web.sent
