#!/usr/bin/env python
"""Run the Alpha Research Agent V0 demo."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alpha_agent.agents.formula_agent import FormulaAgent
from alpha_agent.agents.hypothesis_agent import HypothesisAgent
from alpha_agent.agents.report_agent import ReportAgent
from alpha_agent.datasets.catalog import DataCatalog
from alpha_agent.dsl.operator_registry import operator_coverage
from alpha_agent.dsl.parser import evaluate_formula
from alpha_agent.dsl.validator import validate_formula
from alpha_agent.evaluation.evaluator import evaluate_factor
from alpha_agent.evaluation.quality_gate import apply_quality_gate
from alpha_agent.integrations.feishu_cli import publish_markdown_report
from alpha_agent.inspiration.retriever import retrieve_idea_cards
from alpha_agent.memory.factor_store import FactorStore


def load_config(path: str | Path) -> dict:
    """Read YAML config."""
    with Path(path).open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def build_llm(config: dict, mock: bool):
    """Create mock or DeepSeek client."""
    if mock:
        from alpha_agent.llm.mock_client import MockLLMClient

        return MockLLMClient()
    from alpha_agent.llm.deepseek_client import DeepSeekClient

    llm_cfg = config.get("llm", {})
    return DeepSeekClient(
        model=llm_cfg.get("model", "deepseek-v4-flash"),
        base_url=llm_cfg.get("base_url", "https://api.deepseek.com"),
        temperature=llm_cfg.get("temperature", 0.3),
        max_tokens=llm_cfg.get("max_tokens", 4096),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/demo.yaml")
    parser.add_argument("--mock-llm", action="store_true")
    parser.add_argument("--provider", choices=["sample", "csv", "yfinance"], default="sample")
    parser.add_argument("--input-csv")
    parser.add_argument("--ticker", nargs="*", default=None)
    parser.add_argument("--start-date")
    parser.add_argument("--end-date")
    parser.add_argument("--idea")
    parser.add_argument("--site-source")
    parser.add_argument(
        "--goal",
        default="我想挖掘一个价量背离类因子，用来预测未来 5 日横截面收益。",
    )
    args = parser.parse_args()
    load_dotenv()
    config = load_config(args.config)
    catalog = DataCatalog()
    if args.provider == "csv":
        if not args.input_csv:
            raise ValueError("--input-csv is required when --provider csv")
        provider = catalog.add_csv_provider(args.input_csv)
    else:
        provider = catalog.get_provider(args.provider)
    data = provider.load_panel(
        start_date=args.start_date,
        end_date=args.end_date,
        universe=args.ticker,
        fields=None,
    )
    llm = build_llm(config, args.mock_llm)
    idea_cards = retrieve_idea_cards(
        args.goal,
        user_idea=args.idea,
        site_source=args.site_source,
        llm=llm,
        mock=args.mock_llm,
    )
    idea_dicts = [card.to_dict() for card in idea_cards]
    hypothesis = HypothesisAgent(llm).run(args.goal)
    candidates = FormulaAgent(llm).run(hypothesis, count=5, idea_cards=idea_dicts)
    requested_fields = sorted(
        set(hypothesis.get("variables", []) + [var for card in idea_dicts for var in card.get("variables", [])])
    )
    field_coverage = catalog.match_fields(requested_fields, provider.name)

    eval_cfg = config.get("evaluation", {})
    results: list[dict] = []
    factor_values: list[pd.Series] = []
    used_operators: list[str] = []
    for candidate in candidates:
        validation = validate_formula(candidate["formula"])
        used_operators.extend(validation.get("used_operators", []))
        if not validation["ok"]:
            results.append(
                {
                    "factor_name": candidate["name"],
                    "formula": candidate["formula"],
                    "status": "rejected",
                    "failure_reasons": [validation["error"]],
                    "final_score": -999,
                    "mean_rank_ic_5d": 0,
                    "icir_5d": 0,
                    "group_return_spread_5d": 0,
                    "turnover": 1,
                    "valid_ratio": 0,
                    "complexity_score": 999,
                    "max_corr_with_existing": 1,
                }
            )
            continue
        factor = evaluate_formula(candidate["formula"], data)
        metrics = evaluate_factor(
            candidate["name"],
            candidate["formula"],
            factor,
            data,
            expected_direction=candidate.get("expected_direction", hypothesis.get("expected_direction", "positive")),
            group_num=eval_cfg.get("group_num", 5),
            existing_factors=factor_values,
        )
        gate = apply_quality_gate(metrics, eval_cfg)
        metrics.update(gate)
        results.append(metrics)
        if metrics["status"] == "accepted":
            factor_values.append(factor.rename(candidate["name"]))

    store = FactorStore(eval_cfg.get("db_path", "alpha_agent.db"))
    by_name = {item["name"]: item for item in candidates}
    for result in results:
        store.save_factor(result, hypothesis, logic=by_name.get(result["factor_name"], {}).get("logic", ""))

    Path("outputs").mkdir(exist_ok=True)
    pd.DataFrame(results).to_csv("outputs/factor_results.csv", index=False)
    feishu_status = {"enabled": False}
    data_context = {"provider": provider.name, "rows": len(data), "field_coverage": field_coverage}
    operator_context = operator_coverage(used_operators)
    report_path = ReportAgent().write_report(
        args.goal,
        hypothesis,
        candidates,
        results,
        feishu_status,
        data_context=data_context,
        idea_cards=idea_dicts,
        operator_context=operator_context,
    )
    if config.get("feishu", {}).get("enabled", False):
        title = f"{config['feishu'].get('report_title_prefix', 'Alpha Agent Research Report')} {pd.Timestamp.now():%Y-%m-%d}"
        feishu_status = publish_markdown_report(report_path, title)
        ReportAgent().write_report(
            args.goal,
            hypothesis,
            candidates,
            results,
            feishu_status,
            data_context=data_context,
            idea_cards=idea_dicts,
            operator_context=operator_context,
        )

    accepted = sum(1 for r in results if r["status"] == "accepted")
    print(f"Alpha Research Agent demo completed. candidates={len(results)} accepted={accepted}")
    print(f"Report: {report_path}")
    print("Results: outputs/factor_results.csv")
    print(f"Database: {store.db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
