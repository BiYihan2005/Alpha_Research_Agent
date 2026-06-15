"""Integrated factor evaluator."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_agent.dsl.complexity import formula_complexity
from alpha_agent.evaluation.group_return import group_return_stats
from alpha_agent.evaluation.ic import daily_ic, summarize_ic
from alpha_agent.evaluation.turnover import top_group_turnover


def max_corr_with_existing(factor: pd.Series, existing: list[pd.Series]) -> float:
    """Calculate max absolute correlation against factors evaluated in this run."""
    max_corr = 0.0
    for old in existing:
        aligned = pd.concat([factor, old], axis=1).dropna()
        if len(aligned) > 2:
            corr = aligned.iloc[:, 0].corr(aligned.iloc[:, 1])
            if corr == corr:
                max_corr = max(max_corr, abs(float(corr)))
    return max_corr


def evaluate_factor(
    name: str,
    formula: str,
    factor: pd.Series,
    data: pd.DataFrame,
    expected_direction: str = "positive",
    group_num: int = 5,
    existing_factors: list[pd.Series] | None = None,
) -> dict:
    """Evaluate one factor against 5-day forward returns."""
    factor = factor.reindex(data.index).replace([np.inf, -np.inf], np.nan)
    future_return = data["ret_fwd_5d"]
    ic = summarize_ic(daily_ic(factor, future_return, method="pearson"))
    rank_ic = summarize_ic(daily_ic(factor, future_return, method="spearman"))
    group_stats = group_return_stats(factor, future_return, group_num=group_num)
    turnover = top_group_turnover(factor, group_num=group_num)
    valid_ratio = float(factor.notna().sum() / len(factor)) if len(factor) else 0.0
    complexity = formula_complexity(formula)
    corr = max_corr_with_existing(factor, existing_factors or [])
    sign = -1 if expected_direction == "negative" else 1
    spread = sign * (group_stats["spread"] if group_stats["spread"] == group_stats["spread"] else 0.0)
    turnover_penalty = min((turnover if turnover == turnover else 1.0), 1.0)
    redundancy_penalty = min(corr, 1.0)
    complexity_penalty = min(complexity / 20, 1)
    final_score = (
        0.35 * abs(rank_ic["mean"] if rank_ic["mean"] == rank_ic["mean"] else 0)
        + 0.20 * abs(rank_ic["icir"] if rank_ic["icir"] == rank_ic["icir"] else 0)
        + 0.15 * abs(spread)
        + 0.10 * abs(group_stats["monotonicity"] if group_stats["monotonicity"] == group_stats["monotonicity"] else 0)
        - 0.10 * turnover_penalty
        - 0.05 * redundancy_penalty
        - 0.05 * complexity_penalty
    )
    return {
        "factor_name": name,
        "formula": formula,
        "valid_ratio": valid_ratio,
        "mean_ic_5d": ic["mean"],
        "mean_rank_ic_5d": rank_ic["mean"],
        "icir_5d": rank_ic["icir"],
        "group_return_spread_5d": spread,
        "group_monotonicity_5d": group_stats["monotonicity"],
        "turnover": turnover,
        "max_corr_with_existing": corr,
        "complexity_score": complexity,
        "final_score": final_score,
        "group_returns_5d": group_stats["group_returns"],
    }
