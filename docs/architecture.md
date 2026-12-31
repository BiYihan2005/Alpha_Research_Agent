# 系统架构

```mermaid
flowchart TB
  subgraph Front["前端：只显示，不计算因子"]
    CLI[scripts/run_demo.py]
    WEB[web/ 页面]
  end
  WEB -->|"本机：HTTP"| SRV[scripts/serve.py]
  WEB -->|"在线：Web Worker + Pyodide"| SVC
  WEB -.->|"引擎未启动时：预计算记录，只读"| SNAP[data/snapshot.json]
  SRV --> SVC
  CLI --> SVC["service.py<br/>ResearchService.call(method, params)"]
  SVC --> PLAN[research/ 问题解析、归因、报告]
  SVC --> DSL[dsl/ 校验与解释执行]
  SVC --> EVAL[evaluation/ 度量与判定]
  SVC --> DATA[datasets/ data/ 检查与对齐]
  SVC --> MEM[(memory/ SQLite)]
  PLAN -.->|可选| LLM[agents/ llm/]
```

## 统一入口

所有前端都调用 `ResearchService.call(method, params)`，收到同样的 JSON。可预期的错误以 `{"error": "..."}` 返回。

| 方法 | 作用 |
|---|---|
| `status` `dataset` `bars` `upload` | 可用数据、算子、行情；读取自带 CSV |
| `inspect_csv` `attach` | 识别列名与文件用途；把附加数据按日期和代码合并到已有行情 |
| `market_start` `market_step` `export` | 用用户自己的 Key 逐个代码获取行情，也可按指数获取 A 股成分股，见[行情接口](data-sources.md) |
| `list_models` `connect_model` | 读取可用模型；发一条测试消息后连接 |
| `selection` | 描述行情图上圈选的一段，并起草问题。不显示之后的涨跌 |
| `plan` | 问题 → 假设、待确认选项、候选公式。方向不明确时返回 `needs_input` |
| `validate` | 检查单个公式 |
| `start` `step` | 登记已确认的方案；每次处理一个候选，页面进度因此是真实的 |
| `history` `get` `report` | 读取记录；报告只由记录生成 |
| `window` `next` | 解释 RankIC 图上的一段；下一轮建议 |

## 关键设计

**模型不能绕过校验。** 方案即使被模型或用户改过，`step` 也会重新校验每个公式。模型返回的“已通过”等字段会被忽略。公式由项目内置的解释器执行，不使用 `eval`。限制包括长度 400、节点 120、深度 14、窗口 120。

**描述性结果不进入判定。** 组合回测（`evaluation/portfolio.py`）和 Fama-MacBeth 回归（`evaluation/regression.py`）在判定完成后计算，写入记录供查看。样本外数据未启用时，两者同样不读取样本外部分。中性化会改变因子值，因此属于检验方案的一部分，须在开始前确定。

**实验记忆参与决策。** 系统在三处使用实验记录：复用相同实验的结果；依据尝试次数确定显著性门槛；重新计算已通过的公式以检查冗余。失败记录会在制定新方案时显示，也会提供给模型。

**在线版无需服务器。** GitHub Pages 仅能托管静态文件，无法运行 Python。旧版 Alpha Lens 使用 JavaScript 重写引擎，曾出现两套计算结果不一致的问题。因此，现行版本由浏览器直接执行同一个 Python 包。

**不依赖前端框架与构建工具。** 页面由原生 JavaScript 模块组成，服务端仅使用标准库，运行时依赖为 numpy 和 pandas。

## 浏览器版与本机版的一致性

2026-12-30 使用 Chrome 内核的浏览器完成比对：4 个规则模板示例在 Pyodide 0.29.3 中重算，与本机 Python 3.12、pandas 3.1 的结果逐项比较。5822 个数字在 8 位小数内全部相同，文字也相同。同日使用实时获取的 30 个币种再次比对，2479 个数字全部相同。

首次比对时，8 只股票的增量检验相差约 0.002。原因是部分残差理论上相等，但因浮点误差相差 1e-17，导致排名改变。现行版本在排名前统一舍入至 12 位小数，并有测试覆盖。

自动测试覆盖命令行、HTTP、预计算示例和打包后的引擎。浏览器内的比对目前由人工执行，未纳入 CI。以上比对早于 2026-12-31 新增的附加字段与第 6–20 日预测期，后两项仅验证了浏览器版的导入与合并流程，也早于引擎 0.4.0 新增的组合回测、中性化与 Fama-MacBeth 回归。

## 新增算子

1. 在 `alpha_agent/dsl/operators.py` 用 pandas 实现，仅使用当日及以前的数据。
2. 在 `alpha_agent/dsl/operator_registry.json` 登记签名和说明，设 `implemented: true`。
3. 补充以手算结果核对的测试。

登记但未实现的算子会被校验器拒绝，并说明原因。
