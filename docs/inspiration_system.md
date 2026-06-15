# Inspiration System

The inspiration system is the bridge between open-ended research context and structured formula generation. It converts user observations, source hints and future paper notes into `IdeaCard` objects that downstream agents can consume.

---

## 1. Motivation

Alpha ideas rarely start as clean formulas. They usually begin as fragments:

- a sentence from a research paper;
- a pattern observed in market data;
- a blog post about anomaly families;
- a platform operator example;
- a personal intuition such as “放量滞涨可能代表资金出货”；
- a note that a factor may work only in small-cap stocks or high-volatility regimes.

The purpose of the inspiration layer is not to prove these ideas. Its job is to preserve their source, mechanism, variables and formula templates in a structured format.

---

## 2. IdeaCard schema

An `IdeaCard` contains:

| Field | Meaning |
|---|---|
| `idea_id` | stable identifier for the card |
| `source_type` | `site`, `paper`, `user`, `report`, `manual` |
| `source_name` | source label, such as `QuantPedia` or `user_input` |
| `title` | short idea title |
| `summary` | concise description of the idea |
| `hypothesis` | testable investment hypothesis |
| `variables` | suggested local fields or external variables |
| `factor_family` | anomaly or signal family |
| `expected_direction` | positive, negative, conditional or unknown |
| `horizon` | intended forward-return horizon |
| `candidate_formula_templates` | possible DSL templates |
| `risk_notes` | data, timing, interpretation or robustness risks |
| `created_at` | timestamp |

The schema is intentionally close to the later HypothesisAgent and FormulaAgent inputs.

---

## 3. Source registry

`sites_55.json` stores a local registry of research sources. In the current prototype it is not used for web crawling. Instead, it provides source names and hints so the retriever can attach provenance to IdeaCards.

This design keeps the system deterministic and avoids uncontrolled scraping. Future versions can add explicit fetchers or manual importers, but source attribution should remain separate from formula generation.

---

## 4. User idea extraction

A user can pass a natural-language idea:

```bash
python scripts/run_demo.py \
  --config configs/demo.yaml \
  --mock-llm \
  --idea "放量滞涨可能代表资金出货"
```

The system converts it into an IdeaCard. A strong user idea card should include:

1. the observed phenomenon;
2. likely variables;
3. direction hypothesis;
4. candidate horizon;
5. formula templates;
6. risks and alternative interpretations.

Example:

```json
{
  "source_type": "user",
  "source_name": "user_input",
  "title": "用户观点：价量背离",
  "hypothesis": "Volume expansion without price confirmation may indicate distribution pressure and short-term reversal.",
  "variables": ["close", "volume", "return", "vwap"],
  "factor_family": "price_volume_divergence",
  "expected_direction": "negative",
  "horizon": "5d",
  "candidate_formula_templates": [
    "-rank(ts_delta(close, 5)) * rank(volume / ts_mean(volume, 20))",
    "-rank(ts_corr(return, volume, 10))"
  ],
  "risk_notes": [
    "Volume may represent informed buying rather than distribution.",
    "The signal may be sensitive to liquidity regime."
  ]
}
```

---

## 5. Paper ingestion roadmap

Future paper ingestion can follow this pipeline:

```text
PDF / Markdown / notes
    |
    v
section extraction
    |
    v
research question / variables / sample / mechanism / result extraction
    |
    v
IdeaCard generation
    |
    v
field matching against DataCatalog
    |
    v
FormulaAgent DSL candidate generation
```

The key challenge is not summarizing a paper, but mapping paper concepts to local executable fields. For example:

| Paper concept | Possible local proxy | Risk |
|---|---|---|
| liquidity shock | `volume / ts_mean(volume, 20)` | ignores order-book depth |
| short-term reversal | `-rank(ts_delta(close, 5))` | may mix momentum and reversal regimes |
| information uncertainty | `ts_std_dev(return, 20)` | volatility is only a proxy |
| industry peer effect | `group_rank(..., industry)` | industry labels may be static |
| valuation | external fundamental fields | point-in-time data required |

---

## 6. How agents use IdeaCards

`FormulaAgent` should treat IdeaCards as inspiration, not as mandatory truth. A card may propose templates, but generated formulas still need to satisfy:

- available fields;
- executable operators;
- no future labels;
- reasonable formula complexity;
- clear expected direction;
- diversity across candidates.

`ReportAgent` should include source attribution so future readers know why a formula was tested.

---

## 7. Future extensions

Potential extensions:

- embedding-based retrieval over personal notes;
- deduplication of similar IdeaCards;
- source credibility tags;
- paper-to-variable mapping confidence;
- automatic “missing data” suggestions;
- factor family taxonomy;
- linkage between IdeaCards and accepted/rejected factors in SQLite.
