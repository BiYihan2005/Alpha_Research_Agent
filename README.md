# Alpha Research Agent: An Agent Prototype for Quantitative Factor Research

**Alpha Research Agent** is an AI Agent prototype built around the quantitative factor research workflow. It attempts to connect “research idea → investment hypothesis → factor formula → local computation → metric evaluation → experiment memory → research report → collaborative archiving” into a runnable, testable, and extensible research loop.

The core goal of this project is not to replace quantitative researchers, nor to directly provide trading advice. Instead, it aims to structure the parts of factor research that are most easily scattered, repetitive, and difficult to reproduce: allowing the large language model to understand research goals, propose hypotheses, and generate candidate expressions, while local tools handle data loading, formula validation, factor computation, evaluation metrics, and result storage. This design tries to avoid the problem of “letting the LLM directly write formulas and blindly trusting them” by constraining the model’s generative capability within a verifiable DSL and a reproducible data workflow.

---

## 1. Research Motivation

Quantitative factor research usually has a highly paradoxical nature. On the one hand, sources of inspiration are extremely open-ended: they may come from market microstructure, behavioral finance, company fundamentals, macro variables, research reports, academic papers, trading experience, competition platforms, or personal observations. On the other hand, factors that can truly enter an experimental system must be highly rigorous: fields must be explicit, formulas must be computable, time direction must be correct, out-of-sample testing must be possible, and results must be reproducible.

In personal research or early-stage prototype development, common problems include:

1. **Research ideas are difficult to preserve**: ideas are scattered across chat histories, web pages, paper annotations, Feishu documents, and local notes, making it difficult to trace the source of each factor later.
2. **There is a gap between natural language and formulas**: a financial intuition usually cannot be directly converted into an executable expression. It needs to be translated into variables, operators, lookback windows, cross-sectional ranking, and directional hypotheses.
3. **Formula generation lacks safety boundaries**: directly asking an LLM to output Python code can easily lead to uncontrolled execution, nonexistent fields, look-ahead bias, incorrect function signatures, and other issues.
4. **Evaluation metrics are not unified**: different stages may use IC, RankIC, group returns, turnover, coverage, stability, and other metrics, making experiments hard to compare.
5. **Experiment memory is discontinuous**: if candidate factors, evaluation results, failure reasons, and next-round revision suggestions are not stored in a database, continuous iteration becomes difficult.
6. **Research report preparation is costly**: each experiment requires manual organization of goals, hypotheses, candidate formulas, evaluation metrics, and conclusions, which slows down iteration.

Alpha Research Agent is designed around these problems: the LLM is responsible for generation and organization at the “research semantics layer,” while deterministic tools are responsible for execution at the “computation and validation layer.” This creates a basic framework better suited for personal quantitative research, factor mining practice, and financial AI project demonstration.

---

## 2. Design Philosophy

This project follows several design principles:

### 2.1 LLM generates; tools verify

The LLM may generate investment hypotheses and candidate formulas, but it cannot bypass local validation. All candidate expressions must go through the DSL validator. Only after passing the field whitelist, operator whitelist, AST safety checks, and signature checks will they be passed to the evaluator for computation.

### 2.2 Research workflow should be reproducible

The project retains the `--mock-llm` mode. Mock mode uses fixed structured outputs and is suitable when there is no API key, the network is unavailable, or stable experiment reproduction is required. The real LLM mode and mock mode share the same downstream validation, computation, evaluation, storage, and reporting workflow.

### 2.3 Formula language should be constrained but extensible

The current DSL follows a WorldQuant-style expression format, but only implements a locally executable safe subset. Unimplemented operators can first be added to the registry as metadata, and then gradually supplemented with pandas implementations and tests.

### 2.4 Data providers should share one normalized panel format

All data sources need to be converted into a unified `MultiIndex(date, asset)` panel format, so that the evaluator and DSL parser do not directly depend on the raw format of any specific data platform.

### 2.5 Report is part of the research artifact

Each experiment outputs not only CSV metrics but also a Markdown research report, recording the research goal, structured hypotheses, inspiration cards, candidate formulas, evaluation results, failure reasons, and next-round optimization directions.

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
