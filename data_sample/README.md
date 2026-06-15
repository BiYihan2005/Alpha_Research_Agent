# Sample Data

This directory contains the synthetic OHLCV panel used by the default local run.

The sample exists for reproducibility. It allows the full Alpha Research Agent workflow to run without external data subscriptions, API keys or network access. The values are generated for pipeline testing and should not be interpreted as real market data.

---

## File

```text
data_sample/ohlcv_sample.csv
```

Expected long-format schema:

```csv
date,asset,open,high,low,close,volume,amount,vwap,industry,market_cap
2024-01-02,AAA,10.0,10.5,9.8,10.2,1000000,10200000,10.2,Tech,1000000000
```

During loading, providers normalize this long table into:

```text
index: MultiIndex(date, asset)
columns: open, high, low, close, volume, amount, vwap, industry, market_cap, return, ret_fwd_1d, ret_fwd_5d, ret_fwd_10d
```

---

## Why synthetic data is included

Synthetic data is useful for:

1. verifying parser and operator behavior;
2. running tests without data-vendor dependencies;
3. checking report generation;
4. demonstrating the research loop without exposing private datasets;
5. debugging new operators and quality-gate logic.

It is not useful for judging whether a factor is economically valuable.

---

## Using your own data

Use the CSV provider:

```bash
python scripts/run_demo.py \
  --config configs/demo.yaml \
  --mock-llm \
  --provider csv \
  --input-csv path/to/ohlcv.csv
```

Before using real data, check:

- dates are real trading dates and sorted correctly;
- each `(date, asset)` pair is unique;
- prices and volume are adjusted consistently;
- future-return columns are computed after factor dates;
- delisted assets and universe construction are handled deliberately;
- fundamentals or alternative data are point-in-time safe.
