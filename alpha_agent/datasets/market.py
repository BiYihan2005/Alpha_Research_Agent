"""Daily prices from market data services, each through its own documented interface.

Every adapter follows the provider's API reference (linked in ``PROVIDERS``) and
turns the reply into the same rows: date, asset, open, high, low, close, volume.
Keys belong to the user. They are held in memory and never appear in an error,
a dataset or a record.
"""

from __future__ import annotations

import json
import re
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote, urlencode

import pandas as pd

from alpha_agent import net

US = "AAPL MSFT NVDA AMZN GOOGL META TSLA BRK.B JPM V JNJ WMT PG XOM UNH HD KO PEP COST MRK CVX BAC MCD CSCO DIS INTC PFE NKE CAT IBM".split()
CRYPTO = [f"{c}USDT" for c in ("BTC ETH BNB SOL XRP ADA DOGE AVAX DOT LINK TRX LTC BCH ATOM UNI ETC FIL NEAR APT ARB OP INJ ICP AAVE ALGO VET HBAR XLM SAND GRT").split()]
CHINA = ("600519.SH 601318.SH 600036.SH 601166.SH 600276.SH 600900.SH 601888.SH 600030.SH 600887.SH 601398.SH 601288.SH 601988.SH 600028.SH 601857.SH 600104.SH "
         "600309.SH 600585.SH 601668.SH 601012.SH 603288.SH 000001.SZ 000333.SZ 000651.SZ 000858.SZ 002415.SZ 002594.SZ 300750.SZ 300059.SZ 000002.SZ 002304.SZ").split()

# per_minute is the free plan's limit; the page waits instead of running into it.
PROVIDERS = {
    "binance": {
        "label": "Binance 公开行情", "market": "加密货币", "noun": "币种", "key": False, "browser": True, "per_minute": 600, "days": 1000, "symbols": CRYPTO,
        "about": "不需要 Key。每天按 UTC 零点切分，没有休市日。", "adjusted": "不涉及复权",
        "docs": "https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data", "example": "BTCUSDT",
    },
    "twelvedata": {
        "label": "Twelve Data", "market": "美股及其他市场", "noun": "股票", "key": True, "browser": True, "per_minute": 8, "days": 1095, "symbols": US,
        "about": "免费版每分钟 8 次、每天 800 次。30 只股票约需 4 分钟。", "adjusted": "已按拆股和分红复权",
        "docs": "https://twelvedata.com/docs/market-data/time-series", "signup": "https://twelvedata.com/pricing", "example": "AAPL",
    },
    "massive": {
        "label": "Massive（原 Polygon.io）", "market": "美股", "noun": "股票", "key": True, "browser": True, "per_minute": 5, "days": 725, "symbols": US,
        "about": "免费版每分钟 5 次，提供最近 2 年。30 只股票约需 6 分钟。", "adjusted": "已按拆股复权，未计分红",
        "docs": "https://massive.com/docs/rest/stocks/aggregates/custom-bars", "signup": "https://massive.com/pricing", "example": "AAPL",
    },
    "fmp": {
        "label": "Financial Modeling Prep", "market": "美股", "noun": "股票", "key": True, "browser": True, "per_minute": 250, "days": 1095, "symbols": [s for s in US if "." not in s],
        "about": "免费版限制可查的股票和每天的次数，超出范围的代码会被跳过。", "adjusted": "已按拆股和分红复权",
        "docs": "https://site.financialmodelingprep.com/developer/docs/stable/historical-price-eod-dividend-adjusted", "signup": "https://site.financialmodelingprep.com/developer/docs", "example": "AAPL",
    },
    "tushare": {
        "label": "Tushare Pro", "market": "A 股", "noun": "股票", "key": True, "browser": False, "per_minute": 50, "days": 1095, "symbols": CHINA,
        "about": "120 积分即可使用日线接口，每分钟 50 次。", "adjusted": "接口返回未复权价格，已用每日除权昨收价折算为前复权",
        "docs": "https://tushare.pro/document/2?doc_id=27", "signup": "https://tushare.pro/register", "example": "600519.SH",
    },
}
MAX_SYMBOLS = 100


class MarketError(ValueError):
    """``kind``: ``symbol`` skips one code, ``wait`` can be retried, anything else stops the download."""

    def __init__(self, kind: str, message: str) -> None:
        self.kind = kind
        super().__init__(message)


def today() -> date:
    return datetime.now(timezone.utc).date()


def millis(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() * 1000)


def utc_day(stamp: float) -> date:
    return datetime.fromtimestamp(stamp / 1000, timezone.utc).date()


def clean_symbols(provider: str, text: str) -> list[str]:
    """Accept codes separated by anything reasonable, in the form people usually type them."""
    found: list[str] = []
    for code in re.split(r"[\s,，、;；]+", text.strip().upper()):
        if not code:
            continue
        if provider == "tushare" and re.fullmatch(r"\d{6}", code):
            code += ".SH" if code[0] == "6" else ".SZ" if code[0] in "03" else ".BJ"
        if provider == "binance":
            code = re.sub(r"[-/_]", "", code)
            if not re.search(r"(?<=.)(USDT|USDC|FDUSD|BTC|ETH|EUR|TRY)$", code):
                code += "USDT"
        if not re.fullmatch(r"\d{6}\.(SH|SZ|BJ)" if provider == "tushare" else r"[A-Z0-9][A-Z0-9.\-:/]{0,19}", code):
            raise MarketError("input", f"无法识别代码 {code[:20]}。正确写法例如 {PROVIDERS[provider]['example']}。")
        if code not in found:
            found.append(code)
    if not 2 <= len(found) <= MAX_SYMBOLS:
        raise MarketError("input", f"请填写 2 到 {MAX_SYMBOLS} 个代码。至少 20 个才能得到正式结论。")
    return found


def decode(text: str):
    try:
        return json.loads(text)
    except ValueError as exc:
        raise MarketError("service", "行情服务返回了无法识别的内容。") from exc


def refuse(status: int, message: str = "") -> None:
    """Turn a failed reply into our own words. The service's text may repeat the key, so it is not shown."""
    daily = re.search(r"\bday\b|daily|per day|今日|每天", message, re.I)
    if status == 0:
        raise MarketError("network", "连接不上行情服务。请检查网络，或换一家服务。")
    if status == 401:
        raise MarketError("auth", "API Key 无效，请重新填写。")
    if status == 429:
        raise MarketError("limit", "今天的免费额度已用完。") if daily else MarketError("wait", "达到每分钟次数上限。")
    if status in (402, 403):
        raise MarketError("symbol", "当前套餐不能查询。")
    if status in (400, 404):
        raise MarketError("symbol", "没有找到这个代码。")
    if status == 451:
        raise MarketError("network", "这个服务不向你所在的地区开放，请换一家。")
    if status != 200:
        raise MarketError("service", f"行情服务返回错误 {status}，请稍后重试。")


# -- adapters: (symbol, start, end, key) -> rows ----------------------------
def binance(symbol: str, start: date, end: date, _key: str) -> list[dict]:
    """GET /api/v3/klines. Reply: [open time, open, high, low, close, volume, close time, quote volume, ...]."""
    rows, begin = [], millis(start)
    while begin <= millis(end):
        query = urlencode({"symbol": symbol, "interval": "1d", "startTime": begin, "endTime": millis(end), "limit": 1000})
        status, text = net.request("GET", f"https://data-api.binance.vision/api/v3/klines?{query}")
        refuse(status, text)
        bars = decode(text)
        for bar in bars:
            volume, amount = float(bar[5]), float(bar[7])
            rows.append({"date": utc_day(bar[0]), "open": bar[1], "high": bar[2], "low": bar[3], "close": bar[4], "volume": volume,
                         "amount": amount, "vwap": amount / volume if volume else None})
        if len(bars) < 1000:
            break
        begin = bars[-1][0] + 86_400_000
    return rows


def twelvedata(symbol: str, start: date, end: date, key: str) -> list[dict]:
    """GET /time_series. ``adjust=all`` covers splits and dividends; the default covers splits only."""
    # end_date is a moment (midnight), so one day is added to include the last bar.
    query = urlencode({"symbol": symbol, "interval": "1day", "start_date": start, "end_date": end + timedelta(days=1), "outputsize": 5000, "adjust": "all", "order": "ASC"})
    status, text = net.request("GET", f"https://api.twelvedata.com/time_series?{query}", {"Authorization": f"apikey {key}"})
    reply = decode(text) if status == 200 else {}
    refuse(int(reply["code"]) if reply.get("status") == "error" else status, text)  # Some errors arrive with status 200.
    return [{"date": v["datetime"][:10], **{c: v.get(c) for c in ("open", "high", "low", "close", "volume")}} for v in reply.get("values") or []]


def massive(symbol: str, start: date, end: date, key: str) -> list[dict]:
    """GET /v2/aggs/ticker/{ticker}/range/1/day/{from}/{to}.

    ``t`` was midnight New York time and, since 2026-12-07, is 9 pm the evening before.
    Read as UTC, both fall on the trading day itself.
    """
    status, text = net.request("GET", f"https://api.massive.com/v2/aggs/ticker/{quote(symbol, safe='')}/range/1/day/{start}/{end}?adjusted=true&sort=asc&limit=50000", {"Authorization": f"Bearer {key}"})
    refuse(status, text)
    return [{"date": utc_day(b["t"]), "open": b["o"], "high": b["h"], "low": b["l"], "close": b["c"], "volume": b["v"], "vwap": b.get("vw")} for b in decode(text).get("results") or []]


def fmp(symbol: str, start: date, end: date, key: str) -> list[dict]:
    """GET /stable/historical-price-eod/dividend-adjusted.

    The key goes in the query, as documented: browsers cannot use the header form,
    because the service answers their preliminary request with 401.
    """
    query = urlencode({"symbol": symbol, "from": start, "to": end, "apikey": key})
    status, text = net.request("GET", f"https://financialmodelingprep.com/stable/historical-price-eod/dividend-adjusted?{query}")
    refuse(status, text)
    bars = decode(text)
    if not isinstance(bars, list):
        raise MarketError("symbol", "当前套餐不能查询。")
    return [{"date": b["date"], "open": b["adjOpen"], "high": b["adjHigh"], "low": b["adjLow"], "close": b["adjClose"], "volume": b["volume"]} for b in bars]


def tushare(symbol: str, start: date, end: date, key: str) -> list[dict]:
    """POST api_name=daily. Prices are unadjusted; volume is in lots of 100 and amount in thousands."""
    fields = ["trade_date", "open", "high", "low", "close", "pre_close", "vol", "amount"]
    body = {"api_name": "daily", "token": key, "params": {"ts_code": symbol, "start_date": f"{start:%Y%m%d}", "end_date": f"{end:%Y%m%d}"}, "fields": ",".join(fields)}
    status, text = net.request("POST", "https://api.tushare.pro", {"Content-Type": "application/json"}, json.dumps(body))
    refuse(status, text)
    reply = decode(text)
    code, message = reply.get("code"), str(reply.get("msg") or "")
    if code == 40101:
        raise MarketError("auth", "Token 无效，请重新填写。")
    if code == 40203:
        raise MarketError("wait", "达到每分钟次数上限。") if "分钟" in message else MarketError("limit", "积分不足或今天的次数已用完。日线接口需要 120 积分。")
    if code != 0:
        raise MarketError("service", "Tushare 返回错误，请稍后重试。")
    data = reply.get("data") or {}
    bars = sorted((dict(zip(data.get("fields") or [], item)) for item in data.get("items") or []), key=lambda b: b["trade_date"])
    # pre_close already accounts for dividends and splits, so its gap to yesterday's close is the adjustment.
    factor, factors = 1.0, []
    for before, bar in zip([None, *bars], bars):
        if before and before["close"] and bar["pre_close"]:
            factor *= before["close"] / bar["pre_close"]
        factors.append(factor)
    rows = []
    for bar, f in zip(bars, factors):
        ratio = f / factors[-1]
        rows.append({"date": datetime.strptime(bar["trade_date"], "%Y%m%d").date(), **{c: bar[c] * ratio for c in ("open", "high", "low", "close")},
                     "volume": bar["vol"] * 100 / ratio, "amount": bar["amount"] * 1000, "vwap": bar["amount"] * 10 / bar["vol"] * ratio if bar["vol"] else None})
    return rows


ADAPTERS = {"binance": binance, "twelvedata": twelvedata, "massive": massive, "fmp": fmp, "tushare": tushare}


def fetch(provider: str, symbol: str, start: date, end: date, key: str) -> pd.DataFrame:
    """Prices for one code, checked for shape. Raises :class:`MarketError`."""
    try:
        rows = ADAPTERS[provider](symbol, start, end, key)
        frame = pd.DataFrame(rows)
        if frame.empty:
            raise MarketError("symbol", "这段时间没有数据。")
        frame["date"] = pd.to_datetime(frame["date"])
        for column in frame.columns.drop("date"):
            frame[column] = pd.to_numeric(frame[column], errors="coerce").astype(float)
    except (KeyError, TypeError, IndexError, AttributeError, ValueError) as exc:
        if isinstance(exc, MarketError):
            raise
        raise MarketError("service", "行情服务的返回格式和文档不一致。") from exc
    # An unfinished bar would look like a day of low volume.
    frame = frame[(frame["date"] >= pd.Timestamp(start)) & (frame["date"] <= pd.Timestamp(min(end, today() - timedelta(days=1))))]
    frame = frame.dropna(subset=["open", "high", "low", "close", "volume"]).drop_duplicates("date")
    if frame.empty:
        raise MarketError("symbol", "这段时间没有完整的日线。")
    # Adjusted prices are rounded separately, so a close may sit a hair above the high.
    for column, pick in (("high", "max"), ("low", "min")):
        edge = getattr(frame[["open", "high", "low", "close"]], pick)(axis=1)
        frame[column] = edge.where((edge / frame[column] - 1).abs() < 0.001, frame[column])
    return frame.assign(asset=symbol)


class Download:
    """One download, a code at a time, so a page can show progress and respect free limits."""

    def __init__(self, provider: str, key: str, symbols: list[str], start: date, end: date) -> None:
        self.provider, self.symbols, self.start, self.end = provider, symbols, start, end
        self._key = key
        self.position, self.retries = 0, 0
        self.frames: list[pd.DataFrame] = []
        self.failed: list[dict] = []
        self.sent: list[float] = []
        self.silent = 0  # Codes in a row that got no answer.
        self.postponed: set[str] = set()

    def pause(self) -> float:
        """Seconds to wait before the next request fits the free plan."""
        recent = [t for t in self.sent if time.monotonic() - t < 61]
        limit = PROVIDERS[self.provider]["per_minute"]
        return max(61 - (time.monotonic() - recent[-limit]), 0) if len(recent) >= limit else 0

    def step(self) -> float:
        """Fetch the next code. Returns seconds to wait first, or 0 when progress was made."""
        wait = self.pause()
        if wait > 0:
            return wait
        symbol = self.symbols[self.position]
        self.sent.append(time.monotonic())
        try:
            self.frames.append(fetch(self.provider, symbol, self.start, self.end, self._key))
        except MarketError as exc:
            if exc.kind in ("wait", "network") and self.retries < 2:
                self.retries += 1
                return 61 if exc.kind == "wait" else 5 * self.retries
            self.retries = 0
            if exc.kind == "network":
                self.silent += 1
                if self.silent < 6 and symbol not in self.postponed:  # A dropped connection: try again at the end.
                    self.postponed.add(symbol)
                    self.symbols.append(self.symbols.pop(self.position))
                    return 0
            if exc.kind == "auth" or exc.kind != "symbol" and not self.frames:
                raise
            # Some services hide their "unknown code" reply from web pages, so it looks like no answer.
            self.failed.append({"symbol": symbol, "why": "没有取到。可能是代码不存在，也可能是网络中断。" if exc.kind == "network" else str(exc)})
            if exc.kind != "symbol" and not (exc.kind == "network" and self.silent < 6):  # Keep what was already paid for.
                self.failed += [{"symbol": s, "why": "没有取，前面已停止。"} for s in self.symbols[self.position + 1 :]]
                self.position = len(self.symbols)
                return 0
        else:
            self.silent = 0
        self.position, self.retries = self.position + 1, 0
        return 0

    @property
    def done(self) -> bool:
        return self.position >= len(self.symbols)

    def result(self) -> tuple[pd.DataFrame, dict]:
        """All rows plus the description every report will carry."""
        about = PROVIDERS[self.provider]
        if not self.frames:
            raise MarketError("empty", f"没有取得任何数据。{self.failed[0]['symbol']}：{self.failed[0]['why']}")
        raw = pd.concat(self.frames, ignore_index=True)
        skipped = f" 有 {len(self.failed)} 个代码没有取到：{'、'.join(f['symbol'] for f in self.failed[:8])}。" if self.failed else ""
        return raw, {
            "name": f"真实行情：{about['label']}，{len(self.frames)} 个{about['noun']}", "kind": "api", "noun": about["noun"],
            "about": f"{raw['date'].min():%Y-%m-%d} 至 {raw['date'].max():%Y-%m-%d} 的日线，{today():%Y-%m-%d} 取自 {about['label']}。{about['adjusted']}。{skipped}".strip(),
            "caution": f"代码是现在选的，没有包含已退市的{about['noun']}，结果会偏乐观。没有计入交易成本。",
            "source": f"{about['label']}（{about['docs']}）",
        }
