# 行情接口

各服务均依据官方文档单独实现，代码位于 [`market.py`](../alpha_agent/datasets/market.py)。返回数据统一转换为 `date, asset, open, high, low, close, volume`，随后与其他数据采用相同的检查与检验流程。

| 服务 | 市场 | 接口 | Key 的传递方式 | 在线版 | 复权 |
|---|---|---|---|---|---|
| [Binance 公开行情](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data) | 加密货币 | `GET /api/v3/klines`，`interval=1d` | 不需要 | 可用 | 不涉及 |
| [Twelve Data](https://twelvedata.com/docs/market-data/time-series) | 美股及其他 | `GET /time_series`，`adjust=all` | 请求头 `Authorization: apikey …` | 可用 | 拆股和分红 |
| [Massive（原 Polygon.io）](https://massive.com/docs/rest/stocks/aggregates/custom-bars) | 美股 | `GET /v2/aggs/ticker/{代码}/range/1/day/{起}/{止}` | 请求头 `Authorization: Bearer …` | 可用 | 仅拆股 |
| [Financial Modeling Prep](https://site.financialmodelingprep.com/developer/docs/stable/historical-price-eod-dividend-adjusted) | 美股 | `GET /stable/historical-price-eod/dividend-adjusted` | 网址参数 `apikey` | 可用 | 拆股和分红 |
| [Tushare Pro](https://tushare.pro/document/2?doc_id=27) | A 股 | `POST https://api.tushare.pro`，`api_name=daily` | 请求正文 `token` | 仅限本机版 | 由本项目折算 |

## 接口差异与处理方式

- **Massive 的日期**：从 2026-12-07 起，日线时间戳从纽约时间零点改为前一晚 21:00。按纽约日期换算会提前一日，因此系统按 UTC 取日期，两种时间戳均可正确处理。
- **Tushare 返回未复权价格**：接口中的 `pre_close` 为除权后的昨收价，其与前一日收盘价之比即当日复权比例。系统据此折算前复权价格，无需调用积分要求更高的 `adj_factor`。成交量单位为手，系统同时换算。
- **当日日线尚未完结**：成交量低于全日水平，可能被误判为缩量，因此仅获取截至前一日的数据。
- **FMP 的 Key 通过网址参数传递**：该服务支持请求头，但拒绝浏览器的预检请求，因此网页版只能采用文档中的参数方式。

## 按指数批量获取 A 股

在 Tushare Pro 的 **股票范围** 中选择指数后，系统依次调用以下接口。

| 步骤 | 接口 | 用途 | 积分要求 |
|---|---|---|---|
| 1 | [`index_weight`](https://tushare.pro/document/2?doc_id=96) | 取得成分股名单 | 2000 |
| 2 | [`stock_basic`](https://tushare.pro/document/2?doc_id=25) | 取得行业，依次查询上市、退市和暂停上市的股票 | 2000 |
| 3 | [`daily`](https://tushare.pro/document/2?doc_id=27) | 逐只取得日线 | 120 |
| 4 | [`daily_basic`](https://tushare.pro/document/2?doc_id=32) | 逐只取得每日总市值，单位由万元换算为元 | 2000 |

- **股票池的确定**：取开始日期之前 62 日内最近一期的成分股名单，在整个区间内保持不变。该做法避免使用其后的信息，并保留此后调出指数或退市的股票，但不反映成分调整。
- **行业为当前分类**：`stock_basic` 不提供历史分类，检验记录中已注明。市值为每日数值，不存在该问题。
- **调用次数**：上述接口要求 2000 积分，对应每分钟 200 次。未选择指数且不获取市值和行业时，按每分钟 50 次排队。
- **积分不足**：自选代码时仍可取得日线，页面注明未取得市值和行业。选择指数时，因无法取得名单而终止，并提示所需积分。
- **数量上限**：自选代码最多 600 个。500 只股票、730 个交易日的数据，在开发使用的电脑上检验每个公式约需 1 秒。

以上接口已核对官方文档的参数与返回字段，并以模拟返回数据完成测试，尚未使用有效 Token 取得真实数据。

## 调用次数限制

页面按免费版的每分钟上限排队，并在等待时显示倒计时。因网络中断而失败的代码会在最后重试一次。每日额度用尽时，已取得的数据予以保留。取得的数据可导出为 CSV 文件，供下次直接导入，不再占用调用次数。

## 注意事项

- 各服务对数据用途与再分发有相应条款，使用前请自行确认。本仓库不包含从这些接口取得的价格。
- 自选代码由用户在当前时点选取，不包含已退市标的，结果可能偏于乐观。
- 至少 20 个标的、样本内 60 日、样本外 40 日，方可得出正式结论。

## 新增服务

1. 在 `PROVIDERS` 中注明名称、文档地址、免费版次数和复权方式。
2. 编写函数，参数为代码、起止日期和 Key，返回统一格式的数据行，并登记至 `ADAPTERS`。
3. 依据官方文档中的返回样例补充测试。
