# Alpha Lens · 量化假设检验工作台

把一个市场想法写成公式，用固定规则检验，并记录它**为什么通过或没通过**。

> *Alpha Lens turns a market idea into a formula, tests it under rules fixed in advance, and keeps a record of why it passed or failed. The language model may propose; only deterministic Python code decides. The interface and docs are in Chinese.*

[在线演示](https://biyihan2005.github.io/Alpha_Research_Agent/) · [检验方法](docs/method.md) · [行情接口](docs/data-sources.md) · [架构](docs/architecture.md) · [对旧版本的审计](docs/audit.md) · [部署](docs/deploy.md)

![工作台：每个公式停在哪一步、关键数字和逐项检查](docs/images/workbench.png)

## 它解决什么问题

让模型写因子公式很容易，难的是判断结果可不可信。在没有任何规律的模拟市场里连试 10 个公式，旧版质量门在 **83%** 的市场中至少放行一个。只看样本内 p < 0.05，也有 48% 会误报。

现在这个数字是 **1%**。代价是真规律也会漏掉一部分：

| 100 个从未用于调参的模拟市场 | v0.1 质量门 | 现在 |
|---|---|---|
| 没有规律，检验 1 个假设，误报 | 27% | **0%**（95% 区间 0–3.7%） |
| 没有规律，连试 10 个公式，至少误报一次 | 83% | **1%**（0.2–5.4%） |
| 规律中途消失，仍然放行 | 95% | **7%**（3.4–13.7%） |
| 规律确实存在，成功找出 | 100% | **84%**（75.6–89.9%） |

用 `python scripts/calibrate.py` 可以重跑，约一分钟。原始结果在 [calibration.json](examples/calibration.json)。

## 三分钟跑起来

需要 Python 3.10 以上。不需要 API Key，也不需要联网。

```bash
git clone https://github.com/BiYihan2005/Alpha_Research_Agent.git
cd Alpha_Research_Agent
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python scripts/serve.py
```

打开 <http://127.0.0.1:8765>，点“生成研究方案”，确认后开始检验。

也可以只用命令行。下面的命令会沿着建议自动做三轮：

```bash
python scripts/run_demo.py --rounds 3
```

<details><summary>其他用法</summary>

```bash
# 检验自己的公式。方向必须先说明
python scripts/run_demo.py --formula "rank(ts_std_dev(return, 20))" --outcome lower

# 使用自己的日频数据：date,asset,open,high,low,close,volume
python scripts/run_demo.py --input-csv prices.csv --goal "跌多了会反弹吗"

# 下载行情，需要 pip install -e ".[yfinance]"
python scripts/run_demo.py --ticker AAPL MSFT NVDA --goal "跌多了会反弹吗"

# 用固定回复代替模型，走完接入模型后的全部流程
python scripts/run_demo.py --mock-llm

# 真实模型。把 .env.example 复制为 .env，填写你自己的 Key
python scripts/run_demo.py --llm
```

</details>

## 一个问题怎样走完全程

```mermaid
flowchart LR
  Q["研究问题<br/>打字 · 语音 · 圈选图表"] --> P["假设与公式<br/>规则模板 / 模型 / 自己写"]
  P --> C{"你来确认<br/>方向与参数"}
  C --> V["公式校验<br/>白名单、窗口、类型"]
  V --> F["计算<br/>防泄漏测试"]
  F --> I["样本内<br/>9 项检查中的 7 项"]
  I -->|通过才打开| O["样本外"]
  V & F & I & O --> M[("实验记忆<br/>成功与失败")]
  M -->|去重 · 尝试次数 · 冗余对照| I
  M --> N["归因与下一轮"]
  N --> C
```

模型只参与“假设与公式”和“下一轮建议”。校验、计算、评估、结论和报告都由代码完成，模型说什么都不能改变判定。

## 真实行情示例

30 个加密货币，2024-04-04 至 2026-12-29 的日线，取自 Binance 公开行情。打开网站就能看到完整记录，也可以现场重新获取和计算。

| 问题 | 样本内 RankIC | 样本外 RankIC | 结论 |
|---|---|---|---|
| 放量但涨不动，之后会跑输吗？ | +0.044 | 未打开 | 未通过：方向和假设相反 |
| 跌多了就会涨回来吗？ | +0.035 | 未打开 | 未通过：p = 0.038，试过 2 个公式后要求 ≤ 0.025 |
| 波动小的，未来 5 日更赚钱吗？ | +0.078 | +0.095 | 通过 |

“通过”不等于可以赚钱：这 30 个币种是现在挑的，没有包含已经消失的币种，也没有计入交易成本。

## 自测：有标准答案的市场

问题：**短期交易量突然增加而股价上涨乏力时，未来五日收益是否可能反转？**

系统先指出“反转”有两种意思，请你确认按“跑输”检验，然后给出两个候选和两个对照。同一个公式 `rank(volume / ts_mean(volume, 20)) * (1 - rank(close / ts_delay(close, 5)))` 在四份数据上的结果：

| 数据 | 样本内 RankIC | 样本外 RankIC | 结论 |
|---|---|---|---|
| [合成市场 A：植入了规律](examples/report-effect-found.md) | −0.067 | −0.063 | 通过 |
| [合成市场 B：没有规律](examples/report-nothing-there.md) | −0.007 | 未打开 | 未通过：排序能力太弱 |
| [合成市场 C：规律中途消失](examples/report-effect-expired.md) | −0.063 | +0.003 | 未通过：样本外不成立 |
| [真实行情：8 只美股](examples/report-real-prices.md) | +0.027 | 未打开 | 证据不足：标的太少，方向也相反 |

A、B、C 是有标准答案的考题，规律是人为植入的。A 通过说明**系统能找到它**，不说明真实市场有这个规律。候选公式来自手写模板，也不是模型发现的。

![市场 C：样本内持续下降，样本外走平](docs/images/expired-effect.png)

## 在线版和本机版

| | 在线版 | 本机版 |
|---|---|---|
| 引擎 | 同一份 Python 代码，由 Pyodide 在你的浏览器里运行 | 本机 Python |
| 实验记录 | 只存在这个浏览器里 | 本机 SQLite 文件 |
| 接入真实模型 | 填写自己的 Key，由浏览器直接发给服务商 | 在页面填写，或写入本机 `.env` |
| 打开时看到的结果 | 预计算示例，页面上有标注 | 你自己的记录 |

网页不含任何因子计算代码。两边的结果做过逐项比对，见[架构说明](docs/architecture.md#两边的数字为什么一致)。

## 接入自己的行情

点页面上方的“填写行情接口”，选择服务商，粘贴自己的 Key 和股票代码即可。支持 Binance（免 Key）、Twelve Data、Massive（原 Polygon.io）、Financial Modeling Prep 和 Tushare Pro。

- 每家都按官方文档单独实现，复权、单位和日期的差异见[行情接口](docs/data-sources.md)。
- Tushare 不允许网页直接访问，A 股需要用本机版。
- 免费版有次数限制，页面会自动排队。取到的数据可以保存为 CSV，下次直接载入。

## 接入自己的模型

不接模型也能完整使用。要让模型提出假设和公式，请点页面上方的“填写模型接口”，填写**你自己的** API Key。可选 DeepSeek、Kimi、通义千问、OpenAI、OpenRouter，或任何兼容 OpenAI 格式的服务。连接时会发一条很短的测试消息，确认 Key、模型和余额都可用。

- 项目不提供公用 Key，费用由 Key 的所有者承担。
- Key 只在内存里，不写入实验记录、报告或浏览器存储。刷新在线页面或关闭本机服务后需要重新填写。
- 发给模型的是问题、假设、公式和失败原因，不包含行情数据。

## 测试

```bash
pytest -q
```

目前 221 项全部通过，已在 pandas 2.2 和 3.1 上运行。覆盖非法公式、时间对齐、缺失数据、手算指标、质量门拒绝、实验记忆，各家行情接口的返回格式，命令行、HTTP 和引擎的结果一致性，以及用户的 Key 不会泄漏。

## 局限

- **没有证明任何因子可以赚钱。** 真实行情示例存在幸存者偏差，也没有计入成本。内置的 8 只美股按规则最高只能得到“证据不足”。
- 分组涨跌不是策略收益，没有计入成本、滑点、停牌和涨跌停。
- 样本外只有一段，不是滚动检验。反复查看会让它逐渐失效。
- 多重检验校正只统计本机记录过的尝试。校准结果只适用于这类模拟市场，不能直接外推到真实市场。
- 规则模板只懂成交量、涨跌和波动。遇到否定句或看不懂的条件，它会停下来说明，而不是猜。
- Twelve Data 用官方 demo Key 核对过真实返回。Massive、FMP 和 Tushare 只核对过官方返回样例和无效 Key 的真实报错，没有用有效 Key 取过数据。
- 真实模型路径只用替身做过测试，没有用付费 API 评估过生成质量。
- 语音输入由浏览器提供，部分浏览器会把录音发给其厂商处理；不支持时按钮不会出现。

本项目不连接券商，不自动下单，不提供投资建议。

## 许可

代码使用 [MIT](LICENSE) 许可。数据来源与许可见 [data_sample](data_sample/README.md)。
