# 行情接口

每家服务都按自己的官方文档单独实现，代码在 [`market.py`](../alpha_agent/datasets/market.py)。取回的数据统一成 `date, asset, open, high, low, close, volume`，之后走和其他数据一样的检查与检验。

| 服务 | 市场 | 接口 | Key 放在哪里 | 在线版 | 复权 |
|---|---|---|---|---|---|
| [Binance 公开行情](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data) | 加密货币 | `GET /api/v3/klines`，`interval=1d` | 不需要 | 可用 | 不涉及 |
| [Twelve Data](https://twelvedata.com/docs/market-data/time-series) | 美股及其他 | `GET /time_series`，`adjust=all` | 请求头 `Authorization: apikey …` | 可用 | 拆股和分红 |
| [Massive（原 Polygon.io）](https://massive.com/docs/rest/stocks/aggregates/custom-bars) | 美股 | `GET /v2/aggs/ticker/{代码}/range/1/day/{起}/{止}` | 请求头 `Authorization: Bearer …` | 可用 | 仅拆股 |
| [Financial Modeling Prep](https://site.financialmodelingprep.com/developer/docs/stable/historical-price-eod-dividend-adjusted) | 美股 | `GET /stable/historical-price-eod/dividend-adjusted` | 网址参数 `apikey` | 可用 | 拆股和分红 |
| [Tushare Pro](https://tushare.pro/document/2?doc_id=27) | A 股 | `POST https://api.tushare.pro`，`api_name=daily` | 请求正文 `token` | 只能本机使用 | 由本项目折算 |

## 几个容易出错的地方

- **Massive 的日期**：从 2026-12-07 起，日线时间戳从纽约时间零点改为前一晚 21:00。按纽约日期换算会早一天，这里按 UTC 取日期，新旧两种都正确。
- **Tushare 的价格没有复权**：接口给出的 `pre_close` 是除权后的昨收价，它和前一日收盘价之比就是当天的复权比例。用它折算前复权，不需要调用积分要求更高的 `adj_factor`。成交量单位是手，也一并换算。
- **当天的日线还没走完**：成交量会偏低，看起来像缩量，所以只取到昨天。
- **FMP 的 Key 在网址里**：它支持请求头，但会拒绝浏览器的预检请求，网页只能用文档中的参数写法。

## 次数限制

页面按免费版的每分钟上限排队，等待时显示倒计时。网络中断的代码会放到最后重试一次。每日额度用完时，已经取到的部分会保留。取完后可以保存为 CSV，下次直接载入，不用再花次数。

## 使用前请注意

- 各家服务对数据用途和再分发有自己的条款，请自行确认。本仓库不包含从这些接口取得的价格。
- 代码是现在选的，不包含已退市的标的，结果会偏乐观。
- 至少 20 个标的、样本内 60 日、样本外 40 日，才可能得到正式结论。

## 增加一家服务

1. 在 `PROVIDERS` 里写明名称、文档地址、免费版次数和复权方式。
2. 写一个函数，参数是代码、起止日期和 Key，返回统一的行，并登记到 `ADAPTERS`。
3. 用官方文档里的返回样例补一个测试。
