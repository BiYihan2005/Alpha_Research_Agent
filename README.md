# Alpha Research Agent

A Python prototype for testing quantitative factor formulas. A model proposes a hypothesis and expressions. Local code checks each expression, computes factor values and records why each candidate passed or failed.

[Example report (中文)](examples/demo_report_example.md) · [Example metrics](examples/factor_results_example.csv) · [Run the demo](#3-quick-start) · [Validator tests](tests/test_validator_windows.py)

## 1. One offline experiment

Can price changes and unusual volume help rank stocks by their subsequent five-day returns? The [mock client](alpha_agent/llm/mock_client.py) supplies five fixed candidates, including this one.

```text
-rank(ts_delta(close, 5)) * rank(volume / ts_mean(volume, 20))
```

On the **synthetic** panel, four candidates passed the quality gate. The remaining candidate, `vwap_pressure_003`, had a mean RankIC of −0.0039 and failed both correlation thresholds. The [results CSV](examples/factor_results_example.csv) keeps the rejected row so you can inspect it alongside the others.

## 2. What the demo verifies

**The data already contain reversal.** The [generator](alpha_agent/data/sample_generator.py) adds `-0.35` times the sum of the preceding five log returns to each new log return, using fewer observations at the start. This favors reversal formulas. The leading candidate's mean RankIC of 0.3354 in the [report](examples/demo_report_example.md) reflects that design. Its exact value depends on the seed and formula. The run provides no evidence of a tradable signal.

| Question | What happens today |
|---|---|
| Can I run the whole workflow offline? | Yes. Fixed mock responses go through the same validator, evaluator, quality gate, SQLite store and report writer as model proposals. |
| Does the agent improve its proposals? | No. It performs one generation pass. The demo never calls `CritiqueAgent` or loads the Markdown prompts. |
| Does it detect duplicate factors across runs? | No. It compares with earlier accepted factors in this run only. [FactorStore.get_existing_factor_values()](alpha_agent/memory/factor_store.py) returns an empty list. |
| Does it control for size? | No. The `market_cap_neutralize` helper returns its input and is outside the DSL registry. |

Real-market evaluation would require point-in-time data, a survivorship-aware universe, neutralization, rolling out-of-sample tests, trading costs and portfolio analysis. This project gives no investment advice or guarantee of economic validity. It has no broker connection, order placement, live trading, automatic platform login, alpha submission or private dataset scraping.

## 3. Quick start

From the repository root, use Python 3.10+ in a virtual environment. The mock run needs no API key.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest -q
```

The bundled sample produced this complete terminal output on Python 3.12.

```console
$ make demo
python scripts/run_demo.py --config configs/demo.yaml --mock-llm
Alpha Research Agent demo completed. candidates=5 accepted=4
Report: reports/latest_report.md
Results: outputs/factor_results.csv
Database: alpha_agent.db
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. Without Make, run the Python command printed above. Each run replaces the report and CSV and appends candidate records to SQLite.

<details>
<summary>Try your own research question, input CSV or model</summary>

```bash
python scripts/run_demo.py --mock-llm \
  --idea "放量滞涨可能代表资金出货，短期内未来收益可能反转" \
  --site-source QuantPedia

python scripts/run_demo.py --mock-llm \
  --goal "构造一个短期反转与成交量冲击结合的因子，用于预测未来 5 日横截面收益"

python scripts/run_demo.py --mock-llm --provider csv --input-csv path/to/ohlcv.csv
```

- In mock mode the idea and goal change the recorded context. The five formulas stay fixed. Site hints come from [55 local registry entries](sites_55.json). No pages are crawled.
- Each CSV row needs `date,asset,open,high,low,close,volume`. The [loader](alpha_agent/data/loader.py) estimates a missing VWAP from OHLC and a missing amount from volume times VWAP. Supply `industry` and `market_cap` if formulas need them. An optional [yfinance provider](alpha_agent/datasets/providers/yfinance_provider.py) is available with `python -m pip install -e ".[dev,yfinance]"`.
- For a model run, review [the endpoint and model](configs/demo.yaml), set `DEEPSEEK_API_KEY` locally and omit `--mock-llm`. The [client](alpha_agent/llm/deepseek_client.py) sends prompts to that endpoint. Keep secrets and sensitive research out of prompts and version control. The terminal output above covers the offline path only.

</details>

## 4. Repository Structure

```text
Research goal → HypothesisAgent
Hypothesis + IdeaCards → FormulaAgent → DSL candidates
    Invalid formula → rejection reason
    Valid formula   → evaluate on panel → quality gate
All candidates → SQLite + CSV + Markdown
```

The [demo script](scripts/run_demo.py) coordinates these stages. [Feishu/Lark publication](docs/feishu_cli_usage.md) is optional and disabled in the default configuration.

| Module | Responsibility |
|---|---|
| [inspiration](alpha_agent/inspiration/) and [agents](alpha_agent/agents/) | Convert an idea or source hint to a card, propose formulas and render the report |
| [datasets](alpha_agent/datasets/) and [data](alpha_agent/data/) | Load a panel indexed by date and asset, then compute the return labels |
| [dsl](alpha_agent/dsl/) | Validate the expression and run pandas operators |
| [evaluation](alpha_agent/evaluation/) and [memory](alpha_agent/memory/) | Compute metrics, record failures and store candidate records |

The four [prompt files](alpha_agent/prompts/) are design documents. None is loaded at runtime.

| File | Runtime behavior |
|---|---|
| `hypothesis_prompt.md`, `formula_prompt.md` | Both agents use inline strings in Python. |
| `critique_prompt.md` | The critique class sits outside the running pipeline. |
| `report_prompt.md` | The report writer formats measured values directly in Python. |

## 5. DSL validation boundaries

The [registry](alpha_agent/dsl/operator_registry.json) lists 61 canonical operators, including 48 implemented locally and 13 metadata-only entries. The 17 time-series operators and their aliases share checks for positional and named windows. See the [operator guide](docs/operator_system.md).

### Rejected before computation

| Check | Example | Reason |
|---|---|---|
| Direct calls only | `__import__('os').system('...')` | Attribute calls are outside the allowed syntax |
| Field allowlist | `rank(pe_ratio)`, `rank(ret_fwd_5d)` | Unknown fields and forward labels are excluded |
| Operator status | `trade_when(open, close, volume)` | Registered as metadata only |
| Argument count | `ts_delta(close)` | Missing window |
| Field used as a function | `open(close)` | `open` may only be a field |
| Negative lag | `ts_delay(close, -5)` | A negative shift would expose future observations |
| Zero or computed window | `ts_mean(close, 0)`, `delta(close, 1 - 6)` | A window must be a positive integer literal |
| Missing data field | `rank(5)` | The expression never reads the panel |

### Outside the validator's reach

| Case | Example | Remaining check |
|---|---|---|
| Data timing | `rank(close)` used before the close | Check timestamps and execution assumptions |
| Constant output | `close - close` | The quality gate rejects undefined RankIC after calculation |
| Type mismatch | `rank(5) + close` | The formula has a data field, yet `rank` expects a Series |
| Minimum observations | `ts_mean(close, 1)` | The pandas implementation requires at least two observations |
| Resource usage | A very large window | The evaluator imposes no time or memory budget |

The [parser](alpha_agent/dsl/parser.py) uses Python `eval` with builtins disabled after [AST validation](alpha_agent/dsl/validator.py). This provides no process isolation. Review formulas before running them.

## 6. How a candidate passes

The [evaluator](alpha_agent/evaluation/evaluator.py) compares the factor on each date with the return over the next five observations for each asset. The [quality gate](alpha_agent/evaluation/quality_gate.py) checks all five conditions below using the [demo configuration](configs/demo.yaml).

| Metric | Definition | Passing value |
|---|---|---|
| Valid ratio | Fraction of panel rows with a finite factor value | ≥ 0.80 |
| Mean RankIC | Mean daily cross-sectional Spearman correlation | Finite, absolute value ≥ 0.01 |
| `icir_5d` | Mean daily RankIC divided by its sample standard deviation | Finite, absolute value ≥ 0.10 |
| Redundancy | Maximum absolute Pearson correlation against earlier accepted factors in the run | ≤ 0.70 |
| Complexity | Counts calls, binary and unary operations, plus 0.5 per eligible numeric argument | ≤ 8 |

The two correlation cutoffs for RankIC and `icir_5d` are fixed in code. YAML controls the other thresholds. Despite its name, `max_formula_depth` limits a [complexity score](alpha_agent/dsl/complexity.py).

The output also records mean daily Pearson IC, quantile returns, direction-adjusted top-minus-bottom spread and group monotonicity. Turnover measures the fraction of the current top group absent from the previous one, averaged across dates. The final score ranks candidates using these diagnostics. It does not estimate realized profit.

## 7. Planned work

- Load and test the prompt contracts, then evaluate one critique and revision step against the single-pass baseline.
- Persist aligned factor values for cross-run comparisons.
- Add rolling out-of-sample tests and explicit transaction-cost assumptions.
