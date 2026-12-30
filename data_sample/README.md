# 示例数据

| 文件 | 内容 | 来源与许可 |
|---|---|---|
| `us8_daily.csv` | 8 只美股日线，2023-01-03 至 2024-06-28，共 2992 行 | [securities-js/market-data](https://github.com/securities-js/market-data)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。改动：截取日期区间，统一列名，合并为一个文件 |
| `ohlcv_sample.csv` | v0.1 的合成样本，20 个虚构标的、120 日 | 由 `alpha_agent/data/sample_generator.py` 生成 |

合成市场 A、B、C 不存文件，由 [`scenarios.py`](../alpha_agent/data/scenarios.py) 按固定种子现场生成。

**关于 `us8_daily.csv`**：标的是事后挑选的，存在幸存者偏差；价格未计分红。它用来证明流程能处理真实数据，不能用来支持任何结论。

**关于 `ohlcv_sample.csv`**：生成时写死了很强的 5 日价格反转，而成交量是纯噪声。v0.1 报告里 0.2–0.4 的 RankIC 来自这里，与成交量无关。保留它只为复现旧结果。

## 使用自己的数据

CSV 必须包含 `date, asset, open, high, low, close, volume`，每个标的每天一行。可选列：`amount, vwap, industry, market_cap`。重复行、非正价格、高低价矛盾会被拒绝；缺失、跳价和样本过小会给出提醒。

请自行确认价格已复权、包含退市股票，并且你有权使用这份数据。
