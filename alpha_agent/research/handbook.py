"""Plain Chinese descriptions of every field and operator, plus formulas to learn from.

The page shows this as a reference. Tests compare it with the operator registry and
run every example through the validator, so it cannot drift from what the engine accepts.
"""

FIELDS = [
    ("open", "开盘价", "当日第一笔成交价格"),
    ("high", "最高价", "当日最高成交价格"),
    ("low", "最低价", "当日最低成交价格"),
    ("close", "收盘价", "当日收盘价格"),
    ("volume", "成交量", "当日成交数量"),
    ("amount", "成交额", "当日成交金额。部分数据源不提供该字段"),
    ("vwap", "成交均价", "成交额除以成交量"),
    ("return", "日收益率", "当日收盘价相对前一交易日收盘价的变化率"),
]

OPERATORS = {
    "rank": "当日全部股票的百分位排名，取值大于 0 且不超过 1，数值越大排名越高",
    "zscore": "当日截面标准分，即与均值之差除以标准差",
    "quantile": "当日全部股票的百分位排名，与 rank 等价",
    "normalize": "当日截面标准分，与 zscore 等价",
    "scale": "按当日绝对值之和缩放，使缩放后的绝对值之和为 1",
    "winsorize": "缩尾处理，将当日极端值限制在设定范围内",
    "ts_delay": "d 个交易日前的数值。例如，ts_delay(close, 5) 为 5 个交易日前的收盘价",
    "ts_delta": "当日数值与 d 个交易日前数值之差",
    "ts_mean": "最近 d 个交易日的平均值",
    "ts_median": "最近 d 个交易日的中位数，受个别极端值影响较小",
    "ts_sum": "最近 d 个交易日的合计",
    "ts_std_dev": "最近 d 个交易日的标准差，用于收益率时可衡量波动率",
    "ts_max": "最近 d 个交易日的最大值",
    "ts_min": "最近 d 个交易日的最小值",
    "ts_rank": "当日数值在最近 d 个交易日中的百分位排名，1 表示最大",
    "ts_zscore": "当日数值相对最近 d 个交易日的标准分",
    "ts_scale": "当日数值在最近 d 个交易日最小值与最大值之间的相对位置，取值为 0 至 1",
    "ts_corr": "两个序列最近 d 个交易日的相关系数，取值为 −1 至 1",
    "ts_covariance": "两个序列最近 d 个交易日的协方差",
    "ts_decay_linear": "最近 d 个交易日的线性加权平均，日期越近权重越大",
    "ts_product": "最近 d 个交易日的乘积",
    "ts_arg_max": "最近 d 个交易日中最大值的位置，窗口内最早一日记为 0",
    "ts_arg_min": "最近 d 个交易日中最小值的位置，窗口内最早一日记为 0",
    "ts_count_nans": "最近 d 个交易日中的缺失值数量",
    "add": "加法，等价于 +",
    "subtract": "减法，等价于 −",
    "multiply": "乘法，等价于 *",
    "divide": "除法，等价于 /。除数为 0 时结果记为缺失",
    "inverse": "倒数",
    "reverse": "相反数，用于反转排序方向",
    "abs": "绝对值",
    "log": "绝对值的自然对数，用于压缩数值差距",
    "sqrt": "平方根，负数按 0 处理",
    "power": "幂运算，保留原数值的正负号",
    "signed_power": "幂运算，保留原数值的正负号",
    "sign": "符号函数，正数为 1，负数为 −1，零为 0",
    "max": "两个数值中的较大值",
    "min": "两个数值中的较小值",
    "if_else": "条件成立时返回第一个数值，否则返回第二个数值",
    "greater": "判断第一个数值是否大于第二个数值",
    "less": "判断第一个数值是否小于第二个数值",
    "equal": "判断两个数值是否相等",
    "not_equal": "判断两个数值是否不相等",
    "is_nan": "判断数值是否缺失",
    "group_mean": "当日所属分组（如行业）的平均值",
    "group_neutralize": "减去所属分组的平均值，保留组内差异",
    "group_rank": "所属分组内的百分位排名",
    "group_scale": "所属分组内的缩放",
    "group_zscore": "所属分组内的标准分",
}

CATEGORIES = [
    ("Cross Sectional", "截面算子", "在同一交易日内比较不同股票。"),
    ("Time Series", "时间序列算子", "使用单只股票的历史数据计算。参数 d 为回看的交易日数，须为正整数。"),
    ("Arithmetic", "算术算子", "对数值进行运算或变换。"),
    ("Logical", "逻辑算子", "返回条件判断结果，通常与 if_else 配合使用。"),
    ("Group", "分组算子", "在行业等分组内计算，需要数据包含分组字段。内置行情不提供该字段。"),
]

# (level, name, formula, what it does, a question the rule planner turns into this idea)
EXAMPLES = [
    ("入门", "超跌反弹", "1 - rank(close / ts_delay(close, 5))",
     "计算收盘价相对 5 个交易日前的变化，并反转排名。跌幅越大，因子值越高。",
     "过去 5 日跌幅较大的股票，未来 5 日会跑赢其他股票吗？"),
    ("入门", "低波动", "1 - rank(ts_std_dev(return, 20))",
     "计算最近 20 个交易日收益率的标准差，并反转排名。波动越小，因子值越高。",
     "过去 20 日波动较小的股票，未来 5 日会跑赢其他股票吗？"),
    ("入门", "成交量放大", "rank(volume / ts_mean(volume, 20))",
     "计算当日成交量与最近 20 个交易日均值之比。比值为 2，表示成交量为均值的两倍。",
     "成交量放大的股票，未来 5 日会跑输其他股票吗？"),
    ("进阶", "放量滞涨", "rank(volume / ts_mean(volume, 20)) * (1 - rank(close / ts_delay(close, 5)))",
     "将成交量放大与涨幅落后两项排名相乘，两个条件同时明显时因子值较高。",
     "过去 5 日放量但涨不动的股票，未来 5 日会跑输其他股票吗？"),
    ("进阶", "距 20 日高点的跌幅", "1 - rank(close / ts_max(high, 20))",
     "计算收盘价与最近 20 个交易日最高价之比，并反转排名。距高点越远，因子值越高。", None),
    ("进阶", "收盘价低于成交均价", "rank((vwap - close) / close)",
     "计算成交均价高于收盘价的幅度。收盘价相对越低，因子值越高。", None),
    ("进阶", "量价背离", "1 - rank(ts_corr(close, volume, 10))",
     "计算最近 10 个交易日收盘价与成交量的相关系数，并反转排名。相关系数越低，因子值越高。", None),
]


def handbook() -> dict:
    return {
        "fields": [{"name": n, "label": label, "about": about} for n, label, about in FIELDS],
        "categories": [{"id": i, "title": t, "about": a} for i, t, a in CATEGORIES],
        "examples": [dict(zip(("level", "title", "formula", "about", "question"), row, strict=True)) for row in EXAMPLES],
    }
