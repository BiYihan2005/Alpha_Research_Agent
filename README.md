# Alpha Research Agent：面向量化因子研究的智能体原型

**Alpha Research Agent** 是一个围绕量化因子研究流程构建的 AI Agent 原型。它尝试把“研究想法 → 投资假设 → 因子公式 → 本地计算 → 指标评价 → 实验记忆 → 研究报告 → 协同归档”串成一个可运行、可测试、可扩展的研究闭环。

项目的核心目标不是替代量化研究员，也不是直接给出交易建议，而是把因子研究中最容易分散、重复、不可复现的环节结构化：让大模型负责理解研究目标、提出假设、生成候选表达式，让本地工具负责数据加载、公式校验、因子计算、评价指标和结果存储。这个设计尽量避免“LLM 直接编公式然后盲目相信”的问题，把生成能力限制在可验证的 DSL 和可复现的数据流程内。

---

## 1. Research Motivation

量化因子研究通常有一个很矛盾的特点：一方面，灵感来源极其开放，可能来自市场微观结构、行为金融、公司基本面、宏观变量、研报、论文、交易经验、比赛平台或个人观察；另一方面，真正能够进入实验体系的因子必须非常严格，要求字段明确、公式可计算、时间方向正确、样本外可检验、结果可复现。

在个人研究或早期原型开发中，常见问题包括：

1. **研究灵感难以沉淀**：想法分散在聊天记录、网页、论文批注、飞书文档和本地笔记中，后续很难追踪每个因子的来源。
2. **自然语言到公式存在断层**：一个金融直觉通常不能直接变成可执行表达式，需要转换成变量、算子、窗口期、截面排序和方向假设。
3. **公式生成缺乏安全边界**：如果直接让 LLM 输出 Python 代码，容易出现不可控执行、字段不存在、未来函数、函数签名错误等问题。
4. **评价指标不统一**：不同阶段可能使用 IC、RankIC、分组收益、换手率、覆盖率、稳定性等不同指标，导致实验之间不可比较。
5. **实验记忆不连续**：候选因子、评价结果、失败原因、下一轮修改建议如果不入库，很难形成持续迭代。
6. **研究报告整理成本高**：每轮实验都需要手动整理目标、假设、候选公式、评价指标和结论，影响迭代效率。

Alpha Research Agent 围绕这些问题设计：让 LLM 负责“研究语义层”的生成与组织，让确定性工具负责“计算与验证层”的执行，从而形成一个更适合个人量化研究、因子挖掘练习和金融 AI 项目展示的基础框架。

---

## 2. Design Philosophy

本项目遵循几个设计原则：

### 2.1 LLM generates; tools verify

LLM 可以生成投资假设和候选公式，但不能绕过本地校验。所有候选表达式都必须进入 DSL validator，只有通过字段白名单、算子白名单、AST 安全检查和签名检查后，才会交给 evaluator 计算。

### 2.2 Research workflow should be reproducible

项目保留 `--mock-llm` 模式。mock 模式使用固定的结构化输出，适合在没有 API Key、网络不可用或需要稳定复现实验时使用。真实 LLM 模式与 mock 模式共享后续的校验、计算、评价、存储和报告流程。

### 2.3 Formula language should be constrained but extensible

当前 DSL 参考 WorldQuant 风格的表达方式，但只实现本地可执行的安全子集。未实现的算子可以先进入 registry 作为元数据，再逐步补充 pandas 实现和测试。

### 2.4 Data providers should share one normalized panel format

所有数据源都需要转换为统一的 `MultiIndex(date, asset)` 面板数据，避免 evaluator 和 DSL parser 直接依赖某个数据平台的原始格式。

### 2.5 Report is part of the research artifact

每轮实验不仅输出 CSV 指标，还生成 Markdown 研究报告，记录本轮研究目标、结构化假设、灵感卡片、候选公式、评价结果、失败原因和下一轮优化方向。

---

## 3. End-to-End Workflow

```text
Natural-language research goal
        |
        v
+----------------------+       +----------------------+
| Inspiration Retriever| ----> | IdeaCard Collection  |
| user / site / paper  |       | structured sources   |
+----------------------+       +----------------------+
        |                                |
        v                                v
+----------------------+       +----------------------+
| HypothesisAgent      | ----> | FormulaAgent         |
| investment thesis    |       | DSL candidates       |
+----------------------+       +----------------------+
        |                                |
        +---------------+----------------+
                        v
+------------------------------------------------+
| DSL Validator                                  |
| AST whitelist / field whitelist / operator sig |
+------------------------------------------------+
                        |
                        v
+----------------------+       +----------------------+
| Data Provider        | ----> | Factor Evaluator     |
| sample / csv / yfin  |       | IC / RankIC / groups |
+----------------------+       +----------------------+
                        |
                        v
+----------------------+       +----------------------+
| Quality Gate         | ----> | SQLite Memory        |
| accept / reject      |       | factor experiment DB |
+----------------------+       +----------------------+
                        |
                        v
+------------------------------------------------+
| Markdown Research Report                       |
| local file, optional Feishu/Lark CLI publishing |
+------------------------------------------------+
```

完整运行链路对应 `scripts/run_demo.py`：

1. 读取 `configs/demo.yaml` 配置；
2. 构建数据源 provider；
3. 选择 mock LLM 或 DeepSeek client；
4. 从用户观点和站点注册表中检索/构造 IdeaCard；
5. 用 `HypothesisAgent` 生成结构化投资假设；
6. 用 `FormulaAgent` 生成候选 DSL 因子公式；
7. 用 `validate_formula` 校验公式安全性与可执行性；
8. 用 `evaluate_formula` 在面板数据上计算因子值；
9. 用 evaluator 计算 IC、RankIC、ICIR、分组收益、换手率、覆盖率等指标；
10. 用 `apply_quality_gate` 记录通过/失败原因；
11. 将实验结果写入 SQLite 因子记忆库；
12. 输出 `outputs/factor_results.csv` 和 `reports/latest_report.md`；
13. 如果开启 Feishu/Lark CLI，则将 Markdown 报告发布到协同空间。

---

## 4. Repository Structure

```text
Alpha_Research_Agent/
├── alpha_agent/
│   ├── agents/                    # Hypothesis / Formula / Critique / Report agents
│   ├── data/                      # legacy sample data helpers
│   ├── datasets/                  # provider abstraction, field registry, quality checks
│   ├── dsl/                       # parser, validator, operators, aliases, complexity scoring
│   ├── evaluation/                # IC, RankIC, group return, turnover, quality gate
│   ├── inspiration/               # IdeaCard, source registry, user idea extraction
│   ├── integrations/              # optional Feishu/Lark CLI bridge
│   ├── llm/                       # mock client and DeepSeek-compatible client
│   ├── memory/                    # SQLite schema and FactorStore
│   └── prompts/                   # detailed prompt contracts for each agent
├── configs/
│   └── demo.yaml                  # default local run configuration
├── data_sample/
│   ├── README.md
│   └── ohlcv_sample.csv           # synthetic long-format OHLCV panel
├── docs/
│   ├── dataset_system.md          # provider design and extension guide
│   ├── feishu_cli_usage.md        # optional report publishing through lark-cli
│   ├── inspiration_system.md      # IdeaCard and source design
│   ├── operator_system.md         # DSL operator registry and validation design
│   └── v0_development_blueprint.md# research roadmap and next iterations
├── examples/
│   ├── demo_report_example.md
│   └── factor_results_example.csv
├── reports/
│   └── README.md                  # generated reports are written here
├── scripts/
│   ├── run_demo.py
│   └── publish_report_to_feishu.sh
├── tests/                         # pytest coverage for parser, operators, providers, demo
├── sites_55.json                  # local source registry for research inspiration
├── pyproject.toml
├── requirements.txt
├── Makefile
├── AGENTS.md
├── SECURITY.md
└── README.md
```

---

## 5. Installation

Python 3.10+ is recommended.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

For Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Optional yfinance provider:

```bash
pip install -e ".[dev,yfinance]"
```

---

## 6. Quick Start

### 6.1 Reproducible mock run

```bash
python scripts/run_demo.py --config configs/demo.yaml --mock-llm
```

This does not require any API key. It uses deterministic mock outputs and writes:

```text
outputs/factor_results.csv
reports/latest_report.md
alpha_agent.db
```

### 6.2 Run with a user idea

```bash
python scripts/run_demo.py \
  --config configs/demo.yaml \
  --mock-llm \
  --idea "放量滞涨可能代表资金出货，短期内未来收益可能反转" \
  --site-source QuantPedia
```

### 6.3 Run with a custom research goal

```bash
python scripts/run_demo.py \
  --config configs/demo.yaml \
  --mock-llm \
  --goal "构造一个短期反转与成交量冲击结合的因子，用于预测未来 5 日横截面收益"
```

### 6.4 Run with user CSV data

```bash
python scripts/run_demo.py \
  --config configs/demo.yaml \
  --mock-llm \
  --provider csv \
  --input-csv path/to/ohlcv.csv
```

The CSV should be long-format with at least:

```csv
date,asset,open,high,low,close,volume,amount,vwap,industry,market_cap
2024-01-02,AAA,10.0,10.5,9.8,10.2,1000000,10200000,10.2,Tech,1000000000
```

### 6.5 Run tests

```bash
pytest -q
```

Or use Makefile shortcuts:

```bash
make install
make test
make demo
```

---

## 7. DeepSeek API Configuration

The project supports a DeepSeek-compatible OpenAI client. Real keys should only be stored locally.

```bash
cp .env.example .env
```

Edit `.env`:

```bash
DEEPSEEK_API_KEY=your_real_key_here
```

Then run without `--mock-llm`:

```bash
python scripts/run_demo.py --config configs/demo.yaml
```

The client reads:

```yaml
llm:
  provider: "deepseek"
  model: "deepseek-v4-flash"
  base_url: "https://api.deepseek.com"
  temperature: 0.3
  max_tokens: 4096
```

Security notes:

- `.env` is ignored by `.gitignore`.
- `.env.example` contains only placeholders.
- API keys should never be pasted into prompts, screenshots, notebooks, Markdown files or issue logs.

---

## 8. Factor DSL

The DSL is designed as a safe, restricted expression language. It supports arithmetic operations, cross-sectional transformations, time-series rolling operations and group operations.

Examples:

```text
rank(ts_mean(return, 5))
-rank(ts_delta(close, 5)) * rank(volume / ts_mean(volume, 20))
-rank(ts_corr(return, volume, 10))
rank(ts_rank(volume, 20)) - rank(ts_rank(close, 20))
group_neutralize(rank(close), industry)
```

Compatibility aliases:

| Alias | Internal operator |
|---|---|
| `delay` | `ts_delay` |
| `delta` | `ts_delta` |
| `ts_std` | `ts_std_dev` |
| `ts_cov` | `ts_covariance` |

A formula is accepted only if it passes all validation layers:

1. Python AST node whitelist;
2. variable whitelist from the local panel schema;
3. operator whitelist from `operator_registry.json`;
4. function signature and arity check;
5. unsupported-operator rejection;
6. formula complexity score.

More details: [`docs/operator_system.md`](docs/operator_system.md).

---

## 9. Data System

Current providers:

| Provider | Purpose | External dependency | Notes |
|---|---|---:|---|
| `sample` | deterministic synthetic OHLCV panel | no | default demo provider |
| `csv` | user-supplied long-format panel | no | best path for private research data |
| `yfinance` | Yahoo Finance-style market data | optional | requires `yfinance` package |

All providers normalize output to:

```text
index: MultiIndex(date, asset)
columns: open, high, low, close, volume, amount, vwap, return, industry, market_cap, ...
```

This project intentionally separates provider-specific raw data logic from factor evaluation. Evaluators only see normalized panels, which makes it easier to add AKShare, Tushare, Qlib, JQData, RQData, Wind or other institutional datasets later.

More details: [`docs/dataset_system.md`](docs/dataset_system.md).

---

## 10. Evaluation Metrics

The local evaluator computes a compact but useful set of early-stage factor diagnostics:

| Metric | Meaning |
|---|---|
| IC | correlation between factor value and forward return |
| RankIC | Spearman rank correlation, usually more robust to outliers |
| ICIR | mean IC divided by IC volatility |
| group return spread | top-minus-bottom quantile return difference |
| monotonicity | whether sorted groups show ordered future returns |
| turnover | approximate top-bucket membership change |
| valid ratio | non-null factor coverage |
| max correlation with existing | redundancy proxy against accepted factors |
| complexity score | expression depth and operator complexity proxy |
| final score | research ranking score, not a performance guarantee |

The quality gate currently rejects candidates with insufficient coverage, weak RankIC/ICIR, excessive correlation with existing factors, or excessive formula complexity. These thresholds are configurable in `configs/demo.yaml`.

---

## 11. Inspiration System

The inspiration layer converts heterogeneous research inputs into a shared `IdeaCard` format. This is the bridge between open-ended research context and constrained formula generation.

Supported sources in the current prototype:

1. **User idea**: a natural-language observation or investment intuition passed through `--idea`.
2. **Local source registry**: `sites_55.json`, a curated set of research/source names and hints.
3. **Future paper ingestion**: planned interface for extracting variables, mechanisms, sample constraints and factor templates from PDFs or Markdown notes.

An `IdeaCard` stores:

```text
idea_id, source_type, source_name, title, summary,
hypothesis, variables, factor_family, expected_direction,
horizon, candidate_formula_templates, risk_notes, created_at
```

More details: [`docs/inspiration_system.md`](docs/inspiration_system.md).

---

## 12. Agent Prompts

Detailed prompt contracts are stored under `alpha_agent/prompts/`:

| Prompt file | Role |
|---|---|
| `hypothesis_prompt.md` | transform a research goal into a structured investment hypothesis |
| `formula_prompt.md` | generate executable DSL formula candidates under registry constraints |
| `critique_prompt.md` | review formula logic, leakage risk, redundancy and implementation risk |
| `report_prompt.md` | write a reproducible Markdown research report |

The prompt files are written as explicit contracts: role, input schema, output schema, hard constraints, failure handling and examples. They are intentionally more detailed than the minimal strings currently embedded in the Python agent classes, so they can be used directly in future prompt-loading refactors.

---

## 13. Optional Feishu/Lark CLI Integration

The system can publish local Markdown reports through the official Lark/Feishu CLI. This is optional: the full local research loop still works without Feishu/Lark login.

Official CLI repository:

```text
https://github.com/larksuite/cli
```

Basic setup:

```bash
npx @larksuite/cli@latest install
lark-cli config init --new
lark-cli auth login --recommend
lark-cli auth status
```

Publish a generated report:

```bash
bash scripts/publish_report_to_feishu.sh reports/latest_report.md "Alpha Agent Research Report"
```

More details: [`docs/feishu_cli_usage.md`](docs/feishu_cli_usage.md).

---

## 14. Research Boundaries

The current prototype intentionally does not perform the following actions:

- no broker connection;
- no order placement;
- no live trading;
- no automatic login to WorldQuant BRAIN or other closed platforms;
- no automatic alpha submission;
- no scraping of private or permissioned datasets;
- no guarantee that any generated factor is economically valid;
- no investment advice.

The project should be treated as a research workflow prototype. Any candidate factor requires stricter point-in-time data, survivorship-bias checks, transaction-cost modeling, universe construction, neutralization, sample-out validation and portfolio-level analysis before being considered in a real investment context.

---

## 15. Roadmap

Near-term engineering improvements:

- load prompt templates from `alpha_agent/prompts/` instead of embedding short strings in agent classes;
- add richer formula critique before evaluation;
- add experiment IDs and report lineage to the SQLite store;
- add factor family tags and source attribution to the result CSV;
- add HTML/Streamlit report rendering.

Research-system improvements:

- paper ingestion into IdeaCards;
- richer dataset providers and field metadata;
- industry/size/beta neutralization;
- rolling out-of-sample evaluation;
- regime split and universe robustness checks;
- factor correlation clustering and diversity selection;
- Feishu Base table for experiment registry.

Longer-term direction:

- multi-agent debate between hypothesis generation, formula construction and critique;
- automatic ablation of formula components;
- grammar-constrained factor generation;
- semantic search over prior experiments;
- portfolio construction layer kept separate from the factor research layer.
