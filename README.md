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

## 2. What the demo verifies

**Synthetic data.** The [generator](alpha_agent/data/sample_generator.py) adds `-0.35` times the sum of the previous five log returns to each new log return, using fewer observations at the start. This builds short-term reversal into the sample. The leading reversal formula's mean RankIC of 0.3354 in the [example report](examples/demo_report_example.md) reflects that design. The exact score depends on the seed and formula. It provides no evidence of a tradable signal.

**Implemented.** The offline run passes five fixed formulas through the same DSL validator, pandas evaluator and quality gate as model proposals. It computes IC, RankIC, group returns and turnover, then records both accepted and rejected candidates in SQLite, CSV and Markdown.

**Missing.** The demo runs one generation pass. It never invokes `CritiqueAgent` or loads the four Markdown prompt files. The redundancy check compares a candidate with earlier accepted factors in the same run. [FactorStore.get_existing_factor_values()](alpha_agent/memory/factor_store.py) still returns an empty list. The `market_cap_neutralize` helper is an unimplemented identity placeholder outside the DSL registry.

**Research limits.** Real-market evaluation would require point-in-time data, a survivorship-aware universe, neutralization, rolling out-of-sample tests, transaction costs and portfolio analysis. The project gives no investment advice or guarantee of economic validity. It has no broker connection, order placement, live trading, automatic platform login, alpha submission or private dataset scraping.

---

## 3. End-to-End Workflow

```text
Research goal → HypothesisAgent ─┐
User idea or site hint → IdeaCards ─┴→ FormulaAgent → DSL validation
                                                        ├─ invalid → rejection reason
Panel from data provider ───────────────────────────────┴─ valid → compute → evaluate → quality gate
All candidates → SQLite + CSV + Markdown → optional Feishu/Lark publication
```

---

## 4. Repository Structure

```text
Alpha_Research_Agent/
├── alpha_agent/
│   ├── agents/                    # Hypothesis / Formula / Report, unused Critique
│   ├── data/                      # legacy sample data helpers
│   ├── datasets/                  # provider abstraction, field registry, quality checks
│   ├── dsl/                       # parser, validator, operators, aliases, complexity scoring
│   ├── evaluation/                # IC, RankIC, group return, turnover, quality gate
│   ├── inspiration/               # IdeaCard, source registry, user idea extraction
│   ├── integrations/              # optional Feishu/Lark CLI bridge
│   ├── llm/                       # mock client and DeepSeek-compatible client
│   ├── memory/                    # SQLite schema and FactorStore
│   └── prompts/                   # design notes, not loaded at runtime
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

The mock run needs no API key. Complete terminal output from Python 3.12 on the bundled synthetic panel

```console
$ make demo
python scripts/run_demo.py --config configs/demo.yaml --mock-llm
Alpha Research Agent demo completed. candidates=5 accepted=4
Report: reports/latest_report.md
Results: outputs/factor_results.csv
Database: alpha_agent.db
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

The DSL is a restricted expression language. It supports arithmetic operations, cross-sectional transformations, time-series rolling operations and group operations.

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

### DSL validation boundaries

The [validator](alpha_agent/dsl/validator.py) rejects these examples before evaluation.

| Check | Example | Reason |
|---|---|---|
| Direct calls only | `__import__('os').system('...')` | Attribute calls are outside the allowed syntax |
| Field allowlist | `rank(pe_ratio)`, `rank(ret_fwd_5d)` | Unknown fields and forward labels are excluded |
| Operator status | `trade_when(open, close, volume)` | Registered as metadata only |
| Argument count | `ts_delta(close)` | Missing window |
| Field used as a function | `open(close)` | `open` may only be a field |
| Negative lag | `ts_delay(close, -5)` | A negative shift would expose future observations |
| Zero or computed window | `ts_mean(close, 0)`, `delta(close, 1 - 6)` | Windows require a positive integer literal |
| No data field | `rank(5)` | The expression never reads the panel |

The validator alone cannot resolve the following cases.

| Case | Example | What still matters |
|---|---|---|
| Data timing | `rank(close)` used before the close | The caller must check timestamps and execution assumptions |
| Constant output | `close - close` | The quality gate rejects the undefined RankIC after calculation |
| Type mismatch | `rank(5) + close` | The expression has a field, yet `rank` expects a Series |
| Minimum observations | `ts_mean(close, 1)` | The pandas implementation requires at least two observations |
| Resource usage | A very large window | The evaluator has no time or memory budget |

The [parser](alpha_agent/dsl/parser.py) uses Python `eval` with builtins disabled after validation. This provides no process isolation. Review formulas before running them. See [operator metadata and checks](docs/operator_system.md).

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
| `icir_5d` | mean daily RankIC divided by its sample standard deviation |
| group return spread | top-minus-bottom quantile return difference adjusted for expected direction |
| monotonicity | whether sorted groups show ordered future returns |
| turnover | approximate top-bucket membership change |
| valid ratio | non-null factor coverage |
| max correlation with existing | maximum absolute correlation with earlier accepted factors in the current run |
| complexity score | counts calls, arithmetic operations and eligible literals |
| final score | research ranking score, not a performance guarantee |

The quality gate currently rejects candidates with insufficient coverage, weak RankIC/ICIR, excessive correlation with existing factors, or excessive formula complexity. Coverage, correlation and complexity limits are configurable in `configs/demo.yaml`. RankIC and ICIR cutoffs are fixed in the [gate](alpha_agent/evaluation/quality_gate.py).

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

[Markdown prompt contracts](alpha_agent/prompts/) document the intended inputs and outputs.

| File | Runtime behavior |
|---|---|
| `hypothesis_prompt.md` | Unloaded. HypothesisAgent uses inline strings. |
| `formula_prompt.md` | Unloaded. FormulaAgent uses inline strings. |
| `critique_prompt.md` | Unloaded. CritiqueAgent is outside the demo. |
| `report_prompt.md` | Unloaded. ReportAgent formats metrics directly in Python. |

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

## 14. Roadmap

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
