# 架构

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
  SVC --> PLAN[research/ 理解问题、归因、报告]
  SVC --> DSL[dsl/ 校验与解释执行]
  SVC --> EVAL[evaluation/ 度量与判定]
  SVC --> DATA[datasets/ data/ 检查与对齐]
  SVC --> MEM[(memory/ SQLite)]
  PLAN -.->|可选| LLM[agents/ llm/]
```

## 一个入口

所有前端都调用 `ResearchService.call(method, params)`，收到同样的 JSON。可预期的错误以 `{"error": "..."}` 返回。

| 方法 | 作用 |
|---|---|
| `status` `dataset` `bars` `upload` | 可用数据、算子、行情；读取自带 CSV |
| `market_start` `market_step` `export` | 用用户自己的 Key 逐个代码获取行情，见[行情接口](data-sources.md) |
| `list_models` `connect_model` | 读取可用模型；发一条测试消息后连接 |
| `selection` | 描述行情图上圈选的一段，并起草问题。不显示之后的涨跌 |
| `plan` | 问题 → 假设、待确认选项、候选公式。方向不明确时返回 `needs_input` |
| `validate` | 检查单个公式 |
| `start` `step` | 登记已确认的方案；每次处理一个候选，页面进度因此是真实的 |
| `history` `get` `report` | 读取记录；报告只由记录生成 |
| `window` `next` | 解释 RankIC 图上的一段；下一轮建议 |

## 几个关键决定

**模型不能绕过校验。** 方案即使被模型或用户改过，`step` 也会重新校验每个公式。模型返回的“已通过”等字段会被忽略。公式由自己的解释器执行，不使用 `eval`。限制包括长度 400、节点 120、深度 14、窗口 120。

**实验记忆参与决策。** 它不只是日志，三处判断依赖它：相同实验直接复用；尝试次数决定显著性门槛；通过过的公式会重新计算，用来检查冗余。失败记录会在制定新方案时显示，也会提供给模型。

**在线版不用服务器。** GitHub Pages 只能托管静态文件，不能运行 Python。用 JavaScript 重写一遍引擎，迟早会和 Python 版不一致，旧版 Alpha Lens 就是这样。所以改为把同一个 Python 包交给浏览器执行。

**没有前端框架和构建链。** 页面是几个原生 JavaScript 模块，服务端只用标准库。运行时依赖只有 numpy 和 pandas。

## 两边的数字为什么一致

2026-12-30 用 Chrome 内核的浏览器做过比对：4 个规则模板示例在 Pyodide 0.29.3 中重算，与本机 Python 3.12、pandas 3.1 的结果逐项比较。5822 个数字在 8 位小数内全部相同，文字也相同。同日又用现场获取的 30 个币种比对，2479 个数字也全部相同。

第一次比对并不一致。8 只股票的增量检验相差约 0.002：残差里有些值本该相等，却因浮点误差差了 1e-17，排名随之改变。现在排名前统一舍入到 12 位，并有测试覆盖。

自动测试覆盖命令行、HTTP、预计算示例和打包后的引擎。浏览器内的比对目前是手动步骤，没有进入 CI。

## 增加一个算子

1. 在 `alpha_agent/dsl/operators.py` 用 pandas 实现，只使用当天及以前的数据。
2. 在 `alpha_agent/dsl/operator_registry.json` 登记签名和说明，设 `implemented: true`。
3. 补一个用手算结果核对的测试。

登记但未实现的算子会被校验器拒绝，并说明原因。
