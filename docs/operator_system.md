# Operator and DSL System

The operator system is the reliability core of Alpha Research Agent. LLMs may propose factor formulas, but only the DSL validator and local operator implementation decide whether a formula can be executed.

---

## 1. Why a DSL is necessary

A factor-mining agent that directly executes LLM-generated Python code is risky for three reasons:

1. **security risk**: arbitrary code could read files, call networks or run destructive operations;
2. **research risk**: undefined variables or unsupported functions may silently produce meaningless outputs;
3. **reproducibility risk**: formulas expressed as free-form code are difficult to compare, store and rerun.

The DSL solves this by restricting formulas to a known set of variables and operators.

---

## 2. Formula examples

Executable expressions look like:

```text
rank(ts_mean(return, 5))
-rank(ts_delta(close, 5)) * rank(volume / ts_mean(volume, 20))
-rank(ts_corr(return, volume, 10))
rank(ts_rank(volume, 20)) - rank(ts_rank(close, 20))
group_neutralize(rank(ts_delta(close, 5)), industry)
```

These expressions are parsed through Python AST but evaluated only after whitelist validation.

---

## 3. Core files

| File | Responsibility |
|---|---|
| `alpha_agent/dsl/operators.py` | pandas implementations of executable operators |
| `alpha_agent/dsl/operator_registry.json` | category, signature, window positions, aliases and implementation status |
| `alpha_agent/dsl/operator_registry.py` | registry loading and coverage diagnostics |
| `alpha_agent/dsl/aliases.py` | compatibility aliases such as `delta -> ts_delta` |
| `alpha_agent/dsl/validator.py` | AST, variable, operator and signature validation |
| `alpha_agent/dsl/parser.py` | restricted formula evaluation on normalized panels |
| `alpha_agent/dsl/complexity.py` | formula complexity scoring |

---

## 4. Validation pipeline

The validator parses the formula in expression mode, allows a small set of AST nodes and checks direct calls against the registry. It rejects unknown names, unsupported operators, wrong argument counts, invalid windows and formulas that never reference an allowed data field. A forward label such as `ret_fwd_5d` is available to the evaluator but excluded from the formula namespace.

The parser checks the referenced fields against the input panel before computing the factor. Complexity scoring and the quality gate run **after** computation. These checks do not guarantee that the input data were available as of the signal date.

---

## 5. Operator families

### 5.1 Arithmetic operators

```text
abs, add, subtract, multiply, divide, inverse, reverse, log,
sign, power, signed_power, sqrt, min, max
```

These operators transform numeric Series. Division and logarithms should be used carefully because unstable denominators and non-positive values can create excessive missingness.

### 5.2 Logical operators

```text
if_else, is_nan, greater, less, equal, not_equal
```

Logical operators are useful for regime filters and conditional expressions, but complex conditional formulas should be interpreted cautiously because they can overfit quickly.

### 5.3 Cross-sectional operators

```text
rank, zscore, scale, normalize, winsorize, quantile
```

These operate within each date across assets. They are central for cross-sectional factor research because they remove raw scale differences between assets.

Example:

```text
rank(close / vwap - 1)
```

### 5.4 Time-series operators

```text
ts_delay, ts_delta, ts_mean, ts_std_dev, ts_min, ts_max, ts_sum,
ts_rank, ts_corr, ts_covariance, ts_zscore, ts_scale,
ts_decay_linear, ts_arg_max, ts_arg_min, ts_product, ts_count_nans
```

These operate within each asset through time. `window_args` maps the Python keyword to its zero-based position. For instance, `ts_delay(x, n)` uses `{"n": 1}` and `ts_corr(x, y, n)` uses `{"n": 2}`. Aliases share the canonical operator's checks.

Windows must be positive integer literals. The validator rejects zero, negative lags, booleans, floats, strings and calculated windows such as `1 - 6`. A positive window may still be too short for the operator's minimum observation count.

Example:

```text
-rank(ts_corr(return, volume, 10))
```

### 5.5 Group operators

```text
group_rank, group_zscore, group_neutralize, group_mean, group_scale
```

Group operators use fields such as `industry`. They are useful for removing sector-level effects or comparing stocks within economically similar groups.

Example:

```text
group_neutralize(rank(ts_delta(close, 5)), industry)
```

---

## 6. WorldQuant-style aliases

The project supports a small alias layer for familiar expressions:

| Alias | Internal name |
|---|---|
| `delay` | `ts_delay` |
| `delta` | `ts_delta` |
| `ts_std` | `ts_std_dev` |
| `ts_cov` | `ts_covariance` |

Aliases are normalized before or during validation, so documentation and outputs remain consistent with local implementation names.

---

## 7. Metadata-only operators

Some operators are listed in the registry but intentionally not executable yet:

```text
bucket, trade_when, hump, to_nan,
vec_avg, vec_sum, vec_max, vec_min, vec_stddev, vec_count
```

This split is deliberate. It allows the project to document future DSL coverage while preventing partially implemented operators from running silently.

If a generated formula uses a metadata-only operator, validation should reject it with a clear reason.

---

## 8. Complexity scoring

The score counts calls, binary operations and unary operations, with an extra 0.5 for each numeric literal after the first positional argument in a call. The quality gate compares this score to `max_formula_depth`, despite the configuration key's name. It does not measure nesting depth.

---

## 9. Adding a new operator

Checklist:

1. Implement the pandas operation in `operators.py`.
2. Add metadata to `operator_registry.json`.
3. Add alias if necessary in `aliases.py`.
4. Add validator tests for valid and invalid signatures.
5. Add numerical behavior tests.
6. Add one realistic formula example.
7. Update this document if it creates a new operator family.

Example registry entry for an existing time-series operator

```json
{
  "name": "ts_mean",
  "category": "Time Series",
  "signature": "ts_mean(x, n)",
  "description": "Rolling mean.",
  "implemented": true,
  "aliases": [],
  "implementation": "ts_mean",
  "input_type": "series",
  "output_type": "series",
  "min_args": 2,
  "max_args": 2,
  "window_args": {"n": 1}
}
```

---

## 10. Research cautions

A formula can pass validation and still fail on missing fields or incompatible data types. Before drawing economic conclusions, check the following areas.

- sample-out testing;
- robustness across horizons;
- neutralization checks;
- turnover and transaction-cost analysis;
- factor-correlation analysis;
- stability across market regimes.
