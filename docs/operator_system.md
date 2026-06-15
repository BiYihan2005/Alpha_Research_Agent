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
| `alpha_agent/dsl/operator_registry.json` | metadata: category, signature, aliases, implementation status |
| `alpha_agent/dsl/operator_registry.py` | registry loading and coverage diagnostics |
| `alpha_agent/dsl/aliases.py` | compatibility aliases such as `delta -> ts_delta` |
| `alpha_agent/dsl/validator.py` | AST, variable, operator and signature validation |
| `alpha_agent/dsl/parser.py` | safe formula evaluation on normalized panels |
| `alpha_agent/dsl/complexity.py` | formula complexity scoring |

---

## 4. Validation pipeline

A formula passes through the following checks:

```text
raw formula string
    |
    v
parse to AST
    |
    v
AST node whitelist
    |
    v
variable whitelist
    |
    v
operator registry lookup
    |
    v
function signature / arity check
    |
    v
unsupported-operator rejection
    |
    v
complexity score
    |
    v
safe local evaluation
```

The validator should reject formulas before evaluation if they use:

- undefined variables;
- unsupported operators;
- wrong number of arguments;
- arbitrary function calls;
- imports, attributes, comprehensions or lambdas;
- suspicious future labels such as `ret_fwd_5d`.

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

These operate within each asset through time. Rolling windows should be positive integers and should reflect the hypothesized horizon.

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

Formula complexity is used as a rough interpretability and overfitting proxy. It can reflect:

- number of function calls;
- nesting depth;
- binary operations;
- windowed transformations;
- group operations.

A higher complexity score is not always bad, but complex formulas should need stronger empirical evidence and better economic justification. The default quality gate rejects formulas above the configured `max_formula_depth` threshold.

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

Minimal metadata example:

```json
{
  "name": "ts_median",
  "category": "time_series",
  "signature": ["series", "window"],
  "description": "Rolling median within each asset.",
  "implemented": true,
  "aliases": []
}
```

---

## 10. Research cautions

A formula that passes validation is only syntactically and operationally valid. It is not necessarily economically meaningful. After validation, the formula still needs:

- sample-out testing;
- robustness across horizons;
- neutralization checks;
- turnover and transaction-cost analysis;
- factor-correlation analysis;
- stability across market regimes.
