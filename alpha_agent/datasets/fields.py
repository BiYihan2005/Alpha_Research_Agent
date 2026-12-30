"""What each field means and whether its history can be trusted as of that day."""

FIELDS = {
    "open": ("开盘价", True), "high": ("最高价", True), "low": ("最低价", True), "close": ("收盘价", True),
    "volume": ("成交量", True), "amount": ("成交额；缺失时用成交量 × 均价估算", True),
    "vwap": ("成交均价；缺失时用高低开收的平均估算", True), "return": ("当日收盘相对前一日收盘的涨跌", True),
    # Often back-filled by vendors, so a value may not have been known on that date.
    "market_cap": ("市值；可能是事后回填", False), "industry": ("行业；可能是事后回填", False),
}


def describe(names: list[str]) -> list[dict]:
    return [{"name": n, "about": FIELDS[n][0], "point_in_time": FIELDS[n][1]} for n in names if n in FIELDS]
