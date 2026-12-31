"""Read a Chinese research question with explicit rules. No model is involved.

The parser reports what it understood, what it assumed and what it could not
decide. When the expected direction is missing it asks; it never picks one.
"""

from __future__ import annotations

import re
import unicodedata

DIGITS = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}

VOLUME = {
    "surge": r"放量|量增|量能放大|成交量.{0,8}(?:增加|放大|上升|突增|激增|变大|暴增)|(?:交易量|换手).{0,8}(?:增加|放大|上升|突增|激增|变大)",
    "shrink": r"缩量|量缩|无量|(?:成交量|交易量|换手).{0,8}(?:减少|萎缩|下降|变小|越来越小|没有?跟上|未.{0,3}放大)|量越来越小|没人买",
}
PRICE = {
    "weak": r"滞涨|涨不动|上涨乏力|(?:股价|价格)?.{0,4}(?:乏力|涨幅有限|没怎么涨|不涨|横盘)",
    "down": r"下跌|跌得?[多狠惨深]|大跌|超跌|跌幅|走低|连跌|还在跌|跌了|跌下来|最惨",
    "up": r"上涨|涨得?[多猛好快]|大涨|涨幅|走高|强势|连涨|强者|涨了|涨太",
}
VOLATILITY = {"low": r"低波|波动(?:率)?(?:更|较|很)?(?:小|低)", "high": r"高波|波动(?:率)?(?:更|较|很)?(?:大|高)"}
HIGHER = r"反弹|回升|涨回|继续涨|继续强|还会涨|会涨|跑赢|更强|更赚|更好|恒强|走强|弹一波|能追|抄底|能捡|能接|到底|见底|上车|追进|会上涨"
LOWER = r"回落|回调|跑输|更弱|走弱|继续跌|会跌|要跌|转跌|歇|见顶|出货|下跌风险|会下跌"
REVERSE = r"反转|逆转|均值回归"
NOT = r"(?:没有?|未|并未|不再|不会?|别)(?:再|继续|明显|出现)?"
# Asked about, but there is no field or rule for it. Listed back instead of dropped silently.
UNSUPPORTED = (r"创?新高|创?新低|突破|均线|金叉|死叉|MACD|KDJ|RSI|布林|市盈率|估值|市值|小盘|大盘股|行业|板块|财报|业绩|分红|"
               r"北向|主力|涨停|跌停|停牌|消息|新闻|公告|情绪|龙虎榜|融资|高开|低开|缺口")


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).replace(" ", "")
    return re.sub(r"([一二两三四五六七八九]?十[一二三四五六七八九]?|[一二两三四五六七八九])(?=个?(?:交易)?[日天周])", _number, text)


def _number(match: re.Match) -> str:
    word = match.group(1)
    if "十" not in word:
        return str(DIGITS[word])
    tens, _, units = word.partition("十")
    return str(DIGITS.get(tens, 1) * 10 + DIGITS.get(units, 0))


def first(patterns: dict[str, str], text: str) -> str | None:
    return next((key for key, pattern in patterns.items() if re.search(pattern, text)), None)


def parse_question(question: str) -> dict:
    """Return signals, horizon, windows and the expected outcome (or ``None``)."""
    # 会不会、是不是、能不能 are question forms, not negations.
    text = re.sub(r"(.)不\1", r"\1", normalise(question))
    ahead = re.search(r"(?:未来|之后|随后|接下来|后续|往后|后面|后)的?(\d+)个?(?:交易)?([日天周])", text)
    horizon = int(ahead.group(1)) * (5 if ahead.group(2) == "周" else 1) if ahead else None
    window = re.search(r"第?(\d+)(?:个?(?:交易)?日)?[至到~—–-]第?(\d+)个?(?:交易)?日", text)
    if window:  # "第 6 至 20 日" leaves out the first days, "第 1 至 5 日" does not.
        first_day, last_day = int(window.group(1)), int(window.group(2))
        horizon = last_day if first_day == 1 else f"{first_day}-{last_day}"
    if horizon is None:
        horizon = 5 if re.search(r"下周|未来一周", text) else 1 if re.search(r"第2天|次日|明天", text) else None

    # Split "what is observed" from "what is expected" so that 跌多了会涨 is not read as 涨.
    marks = [m.start() for p in (HIGHER, LOWER, REVERSE, r"未来|随后|之后|接下来|后续|后面") if (m := re.search(p, text))]
    cut = min((c for c in marks if c > 0), default=len(text))
    observed, expected = text[:cut], text[cut:]
    if not any(first(p, observed) for p in (PRICE, VOLUME, VOLATILITY)):
        observed = text

    back = re.search(r"(?:过去|最近|近|前|连续?|连跌|连涨)的?(\d+)个?(?:交易)?([日天周])", observed)
    lookback = int(back.group(1)) * (5 if back.group(2) == "周" else 1) if back else None
    # A negated condition or expectation is handed back to the user. Guessing its
    # opposite is how a question ends up answered the wrong way round.
    negated = re.search(NOT + r"(?:放量|缩量|放大|萎缩|下跌|大跌|上涨|大涨|跌(?!下))", observed)
    denied = bool(re.search(NOT + rf"(?:{HIGHER}|{LOWER}|涨|跌|强|弱)", text[max(cut - 4, 0):]))
    higher = bool(re.search(HIGHER + r"|上涨|涨吗", expected))
    lower = bool(re.search(LOWER + r"|下跌|跌吗", expected))
    outcome = None if denied else "higher" if higher and not lower else "lower" if lower and not higher else None
    return {
        "volume": first(VOLUME, observed), "price": first(PRICE, observed), "volatility": first(VOLATILITY, observed),
        "horizon": horizon, "lookback": lookback, "outcome": outcome, "denied": denied,
        "negated": negated.group(0) if negated else None,
        "ignored": list(dict.fromkeys(re.findall(UNSUPPORTED, text))),
        "reversal": outcome is None and not denied and bool(re.search(REVERSE, expected)),
    }
