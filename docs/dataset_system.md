# Dataset System

The dataset system defines how raw data enters Alpha Research Agent. The main design goal is to isolate provider-specific formats from the rest of the research pipeline. Once a provider returns a normalized panel, the DSL parser, evaluator, quality gate and report writer should not need to know where the data originally came from.

---

## 1. Provider abstraction

All data providers inherit from `DataProvider`:

```python
class DataProvider(ABC):
    name: str
    requires_api_key: bool

    def list_fields(self) -> list[FieldMetadata]: ...
    def load_panel(self, start_date=None, end_date=None, universe=None, fields=None) -> pd.DataFrame: ...
    def normalize(self, raw) -> pd.DataFrame: ...
```

The provider contract has three responsibilities:

1. describe available fields;
2. load or generate raw data;
3. normalize data into the canonical panel format.

---

## 2. Canonical panel format

Every provider should return:

```text
index: pandas.MultiIndex(date, asset)
columns: field names
```

Recommended minimum fields:

| Field | Meaning | Type | Notes |
|---|---|---|---|
| `open` | open price | numeric | adjusted consistently with close |
| `high` | high price | numeric | same adjustment basis |
| `low` | low price | numeric | same adjustment basis |
| `close` | close price | numeric | core price field |
| `volume` | trading volume | numeric | non-negative |
| `amount` | traded value | numeric | optional but useful |
| `vwap` | volume-weighted average price | numeric | can be approximated if unavailable |
| `return` | close-to-close return | numeric | derived from close |
| `industry` | industry group | categorical | used by group operators |
| `market_cap` | market capitalization | numeric | used for size control |

Forward-return labels such as `ret_fwd_1d`, `ret_fwd_5d` and `ret_fwd_10d` are target variables for evaluation. They must not be available to formula generation as ordinary factor fields.

---

## 3. Field metadata

`FieldMetadata` stores the research context of a field:

```python
@dataclass(frozen=True)
class FieldMetadata:
    field: str
    description: str
    type: str
    frequency: str
    source: str
    region: str
    asset_class: str
    coverage: str
    requires_api_key: bool
    point_in_time_safe: bool
    local_column: str
```

This metadata is important because LLM-generated formulas can only be meaningful if fields are explicit. For example, `market_cap` may be available but not point-in-time safe if it is reconstructed from a later database snapshot. `industry` may be available but stale if classifications are not time-indexed.

---

## 4. Current providers

### 4.1 SampleProvider

Purpose: deterministic local pipeline testing.

Characteristics:

- no external dependency;
- no API key;
- synthetic assets and dates;
- consistent OHLCV-style schema;
- suitable for parser, evaluator and report tests.

Limitations:

- no economic interpretation;
- no real liquidity constraints;
- no market regime structure;
- no survivorship-bias information.

### 4.2 CSVProvider

Purpose: user-supplied research data.

Expected format:

```csv
date,asset,open,high,low,close,volume,amount,vwap,industry,market_cap
```

Recommended checks before loading private data:

1. one row per `(date, asset)`;
2. no duplicated index after normalization;
3. prices and volumes are adjusted consistently;
4. delisting, suspensions and missing dates are treated explicitly;
5. industry and market-cap fields are timestamped or otherwise point-in-time safe;
6. data license allows local research use.

### 4.3 YFinanceProvider

Purpose: quick public-market experimentation when the optional `yfinance` package is installed.

Limitations:

- field coverage is narrower than institutional equity datasets;
- corporate-action adjustments should be reviewed;
- data is not a substitute for a point-in-time research database.

---

## 5. Field matching

`DataCatalog.match_fields()` compares variables requested by the hypothesis and IdeaCards with provider fields. This helps identify whether a generated research idea is executable on the current dataset.

Example output:

```json
{
  "available_fields": ["close", "return", "volume", "vwap"],
  "matched_fields": ["close", "volume"],
  "missing_fields": ["analyst_revision"],
  "suggested_sources": {"analyst_revision": ["future_provider"]}
}
```

This is useful because not every good economic idea can be tested with OHLCV data. Missing fields should be treated as research constraints, not silently replaced by unrelated variables.

---

## 6. Data quality checks

`check_panel_quality()` currently verifies:

- row count;
- missing required fields;
- duplicated `(date, asset)` index;
- null ratios for key fields;
- basic pass/fail status.

Suggested future checks:

- non-positive price detection;
- negative volume detection;
- extreme return winsorization diagnostics;
- stale price detection;
- universe membership consistency;
- split-adjustment anomalies;
- missing industry or market-cap coverage;
- date continuity by asset.

---

## 7. Adding a new provider

Recommended implementation steps:

1. Create `alpha_agent/datasets/providers/<name>_provider.py`.
2. Implement `DataProvider` methods.
3. Normalize provider output into `MultiIndex(date, asset)`.
4. Return `FieldMetadata` for every available field.
5. Add provider registration to `DataCatalog` if it should be a default option.
6. Add tests for schema, field list and a small load call.
7. Document API requirements and data license limitations.
8. Keep credentials outside the repository.

Provider skeleton:

```python
class MyProvider(DataProvider):
    name = "my_provider"
    requires_api_key = True

    def list_fields(self):
        return [...]

    def load_panel(self, start_date=None, end_date=None, universe=None, fields=None):
        raw = self._download_or_read(...)
        return self.normalize(raw)

    def normalize(self, raw):
        df = raw.copy()
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index(["date", "asset"]).sort_index()
        return df
```

---

## 8. Data roadmap

Potential future sources:

| Source family | Possible provider | Research use |
|---|---|---|
| A-share public data | AKShare / Tushare | prices, finance, macro, announcements |
| research platform data | Qlib | standardized factor research pipeline |
| institutional data | Wind / JQData / RQData | richer point-in-time fields |
| global public data | yfinance / Stooq | quick global experiments |
| alternative data | news / filings / transcripts | sentiment and event factors |
| user uploads | CSV / Parquet | private experiments |

All future providers should preserve the same rule: raw data may vary, but the evaluator sees one normalized panel contract.
