# Research Blueprint and Development Roadmap

This document describes the current Alpha Research Agent prototype and a practical roadmap for turning it into a deeper personal alpha-research system.

---

## 1. Current prototype scope

The current version implements a minimum viable research loop:

```text
research goal
-> structured hypothesis
-> inspiration cards
-> DSL formula candidates
-> formula validation
-> local factor computation
-> IC / RankIC / group-return evaluation
-> quality gate
-> SQLite factor memory
-> Markdown report
-> optional Feishu/Lark CLI archive
```

The system is intentionally narrow. It prioritizes reproducibility, safety and inspectability over aggressive automation.

---

## 2. Research loop decomposition

### 2.1 Research goal intake

Input can be a broad target such as:

```text
构造一个价量背离类因子，用来预测未来 5 日横截面收益。
```

The system should preserve the original user wording because future review often depends on the initial intuition.

### 2.2 Hypothesis structuring

The first agent converts the goal into:

- factor family;
- variables;
- expected direction;
- holding horizon;
- economic mechanism;
- risk notes.

This reduces ambiguity before formula generation.

### 2.3 Inspiration retrieval

The inspiration layer can add context from:

- user-provided idea;
- local source registry;
- future paper notes;
- prior factor memory.

Each source becomes an IdeaCard so formula generation has structured context rather than raw notes.

### 2.4 Formula generation

Formula candidates should be diverse and executable. A good batch should include variations in:

- price-only vs price-volume mechanisms;
- short vs medium rolling windows;
- correlation vs ratio vs rank-transform designs;
- neutralized vs raw versions;
- volatility-conditioned versions.

### 2.5 Validation

Validation is not optional. It should reject:

- undefined fields;
- unsupported operators;
- future labels;
- invalid signatures;
- excessive complexity.

### 2.6 Evaluation

The current evaluator uses early-stage diagnostics. The result should answer:

- Does the factor have any monotonic relation with forward returns?
- Is the IC stable enough to inspect further?
- Does the factor have enough coverage?
- Is it redundant with already accepted candidates?
- Is turnover likely to make it impractical?

### 2.7 Memory and report

Accepted and rejected factors should both be remembered. Rejections prevent repeated mistakes and make later prompt revisions more targeted.

---

## 3. Current strengths

1. **Local-first reproducibility**: mock LLM mode allows deterministic runs.
2. **Safe formula execution**: DSL validation avoids arbitrary code execution.
3. **Extensible provider abstraction**: new datasets can be added without rewriting evaluators.
4. **Operator metadata**: registry separates implemented operators from roadmap operators.
5. **Research artifact generation**: reports document hypotheses, formulas, metrics and next steps.
6. **Optional collaboration layer**: Feishu/Lark CLI can archive reports without becoming a hard dependency.

---

## 4. Current limitations

1. **Prompt templates are documented but not fully loaded by agent classes yet**: the Python classes currently use compact embedded strings. A future refactor should load the richer Markdown prompts.
2. **CritiqueAgent is underused**: formula critique should be inserted between generation and evaluation.
3. **Evaluation is early-stage**: current metrics are useful for screening but not enough for production-grade factor validation.
4. **Data coverage is narrow**: sample/csv/yfinance are not a full point-in-time equity research database.
5. **No portfolio construction**: factor research is separate from weighting, risk model, transaction cost and execution.
6. **No automatic paper parser yet**: paper-to-IdeaCard remains a roadmap item.

---

## 5. Next engineering milestones

### Milestone A: Prompt loading refactor

- load Markdown prompts from `alpha_agent/prompts/`;
- add prompt version IDs;
- store prompt version in experiment memory;
- test that prompt loading does not break mock mode.

### Milestone B: Critique before execution

- call CritiqueAgent after FormulaAgent;
- reject or revise formulas with high leakage risk;
- record critique JSON in report;
- compare results with and without critique.

### Milestone C: Richer experiment memory

- add experiment table;
- store run ID, config hash, prompt version and data provider;
- link factors to IdeaCards;
- add query functions for historical factor families.

### Milestone D: Data provider expansion

- add Parquet provider for larger local datasets;
- add AKShare/Tushare-style provider abstraction if credentials are available;
- add point-in-time metadata flags;
- add field availability diagnostics by date and universe.

### Milestone E: Report upgrade

- add plots: IC time series, group return bars, turnover line;
- export HTML in addition to Markdown;
- add factor cards with formula, logic, status and failure reasons;
- include reproducibility block: command, config, git commit if available.

---

## 6. Next research milestones

### 6.1 Neutralization

Add industry and market-cap neutralization to distinguish raw anomaly signals from sector or size exposure.

Candidate formulas:

```text
group_neutralize(rank(ts_delta(close, 5)), industry)
group_zscore(rank(volume / ts_mean(volume, 20)), industry)
```

### 6.2 Horizon robustness

Evaluate the same factor on 1d, 5d, 10d and 20d forward returns. A factor whose direction flips randomly across horizons may be unstable or incorrectly specified.

### 6.3 Rolling sample-out validation

Split by time:

```text
train period -> formula search and threshold calibration
validation period -> candidate selection
test period -> final untouched evaluation
```

### 6.4 Factor diversity selection

Cluster accepted factors by correlation and keep representatives from different families. Avoid storing many nearly identical formulas that only differ by window length.

### 6.5 Cost-aware screening

Add turnover-adjusted score:

```text
adjusted_score = information_score - cost_penalty * turnover
```

This keeps high-turnover candidates from dominating early rankings without cost awareness.

---

## 7. Long-term direction

The long-term vision is a personal alpha research operating system:

```text
papers / notes / websites / user ideas
    -> IdeaCard memory
    -> hypothesis generation
    -> formula generation
    -> critique and repair
    -> local validation
    -> robust evaluation
    -> factor memory
    -> report and collaboration archive
    -> next-experiment planning
```

The system should remain modular. Formula research, data ingestion, reporting, collaboration and trading should be separate layers. Keeping these boundaries clear makes the project easier to audit, safer to extend and more credible as a research system.
