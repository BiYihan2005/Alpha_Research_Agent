# Agent Development Notes

This file records development conventions for Alpha Research Agent. The project is organized as a research workflow system rather than a pure chatbot. Every new component should preserve the separation between language-model reasoning, deterministic computation and auditable research artifacts.

---

## 1. Core architecture principle

The system should follow this boundary:

```text
LLM agents: understand, hypothesize, propose, explain, critique
Local tools: validate, compute, evaluate, store, render, publish
```

Do not let LLM output bypass local validation. Generated formulas must pass the DSL validator before evaluation. Generated reports should summarize stored experiment results instead of inventing metrics.

---

## 2. Agent responsibilities

### HypothesisAgent

Transforms a natural-language research target into a structured investment hypothesis. The output should include factor family, candidate variables, expected direction, holding period and risk notes.

### FormulaAgent

Converts a structured hypothesis plus optional IdeaCards into executable DSL candidates. It should only use fields available in the data catalog and operators registered in `alpha_agent/dsl/operator_registry.json`.

### CritiqueAgent

Reviews formula candidates before or after evaluation. Useful checks include future information leakage, formula redundancy, excessive nesting, unmotivated windows, unstable denominators and weak economic interpretation.

### ReportAgent

Writes a reproducible Markdown report from actual pipeline outputs. It should not fabricate metrics or hide rejected factors. Failure reasons are part of the research record.

---

## 3. DSL and operator rules

1. Never execute arbitrary user-provided Python code.
2. All executable operators must be registered in `alpha_agent/dsl/operator_registry.json`.
3. Every new operator needs:
   - pandas implementation in `alpha_agent/dsl/operators.py`;
   - registry metadata: category, signature, description, implementation status;
   - at least one unit test;
   - a short example in `docs/operator_system.md` if it introduces a new family of expressions.
4. Unsupported operators may exist in the registry as metadata, but validation must reject them before execution.
5. Window arguments should be positive integers. Avoid hidden look-ahead behavior.

---

## 4. Dataset provider rules

All providers must return a normalized `pandas.DataFrame` with:

```text
index: MultiIndex(date, asset)
columns: open, high, low, close, volume, amount, vwap, return, industry, market_cap, ...
```

Provider-specific raw schemas should be normalized inside provider classes. Evaluators and DSL functions should not depend on raw vendor naming conventions.

When adding a provider:

1. implement `DataProvider`;
2. add field metadata through `FieldMetadata`;
3. include point-in-time safety notes;
4. add at least one test for schema normalization;
5. document account/API requirements without committing credentials.

---

## 5. Prompt rules

Prompt templates live in `alpha_agent/prompts/`. They are written as explicit contracts and should include:

- role definition;
- allowed inputs;
- required output schema;
- hard constraints;
- forbidden behavior;
- examples;
- failure handling.

When editing prompts, prefer precise constraints over vague style instructions. The goal is to reduce invalid formulas and unsupported field usage.

---

## 6. Reproducibility

Keep `--mock-llm` deterministic. It is the baseline for testing the full pipeline without external API calls. Any change that breaks mock reproducibility should be treated as a regression unless intentionally documented.

Useful commands:

```bash
pip install -e ".[dev]"
pytest -q
python scripts/run_demo.py --config configs/demo.yaml --mock-llm
python scripts/run_demo.py --config configs/demo.yaml --mock-llm --idea "放量滞涨可能代表资金出货"
```

---

## 7. Security and privacy

Never commit:

- `.env`;
- API keys;
- Feishu/Lark tokens or login artifacts;
- local SQLite databases;
- private market data;
- generated outputs that contain private research notes;
- screenshots containing accounts, tokens or terminal credentials.

Use `.env.example` for placeholder configuration only.

---

## 8. Documentation style

Documentation should present this repository as a personal quantitative research system. Avoid framing it as a generic scaffold or superficial demo. Focus on research motivation, system design, extensibility, evaluation discipline and practical limitations.
