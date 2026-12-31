"""The fixed procedure every candidate goes through.

Four questions are answered separately, because they fail for different reasons:

1. legality     may this formula be executed?            (dsl/validator.py)
2. computation  did it produce usable values, and do past values stay the same
                when future rows are changed?            (:func:`compute_factor`)
3. measurement  what are RankIC, group returns, ...?     (:func:`measure`)
4. judgement    is that enough evidence?                 (:func:`judge`)

The out-of-sample segment is only opened for candidates that already passed
in-sample, so failed ideas do not use it up.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace

import numpy as np
import pandas as pd

from alpha_agent.data.loader import forward_return
from alpha_agent.dsl.complexity import formula_complexity
from alpha_agent.dsl.parser import evaluate_formula
from alpha_agent.evaluation import metrics as m
from alpha_agent.evaluation.portfolio import backtest
from alpha_agent.evaluation.regression import NEUTRAL, exposures, fama_macbeth, neutralise

ENGINE_VERSION = "0.4.0"
HORIZONS = (1, 5, 10, 20)
WINDOWS = {(0, h) for h in HORIZONS} | {(5, 20)}  # (days left out, last day)


@dataclass(frozen=True)
class EvalSpec:
    """All thresholds in one place. Stored with every run."""

    horizon: int = 5
    groups: int = 5
    in_sample: float = 0.6
    alpha: float = 0.05
    min_rank_ic: float = 0.02
    min_coverage: float = 0.8
    min_assets: int = 20
    min_days_in: int = 60
    min_days_out: int = 40
    max_correlation: float = 0.7
    max_complexity: float = 14
    skip: int = 0  # Days left out before the return starts. 5 with horizon 20 means days 6 to 20.
    neutral: tuple[str, ...] = ()  # Exposures removed from the factor before anything is measured.
    cost: float = 0.001  # Assumed cost of one buy or one sale. Used by ``after_cost`` only, never by the gate.

    def __post_init__(self) -> None:
        if (self.skip, self.horizon) not in WINDOWS:
            raise ValueError("预测期只支持 1、5、10、20 个交易日，或第 6–20 个交易日。")
        if self.groups not in (3, 5, 10) or not 0.4 <= self.in_sample <= 0.8:
            raise ValueError("分组数或样本内比例超出允许范围。")
        if any(k not in NEUTRAL for k in self.neutral) or tuple(k for k in NEUTRAL if k in self.neutral) != self.neutral:
            raise ValueError("中性化只支持行业和市值。")

    @property
    def holding(self) -> int:
        return self.horizon - self.skip

    def to_dict(self) -> dict:
        values = asdict(self)
        if not self.skip:  # Same record as before the option existed.
            del values["skip"]
        values["neutral"] = list(self.neutral)
        if not self.neutral:
            del values["neutral"]
        return values


class ComputeError(ValueError):
    """The formula was legal but its values cannot be used."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


def p_text(p: float) -> str:
    return "p < 0.0001" if p < 0.0001 else f"p = {p:.4f}"


def wide(series: pd.Series) -> np.ndarray:
    """Panel column to a date x asset matrix."""
    return series.unstack("asset").to_numpy(float)


def compute_factor(formula: str, panel: pd.DataFrame, min_coverage: float = 0.0) -> tuple[np.ndarray, dict]:
    """Compute values and test that they do not depend on the future.

    The test is empirical: scramble every row after a cut date, recompute, and
    compare the values up to the cut. Any difference means future data leaked in,
    whatever the operator implementation claims.
    """
    values = evaluate_formula(formula, panel)
    matrix = wide(values)
    finite = np.isfinite(matrix)
    tradable = np.isfinite(wide(panel["close"]))
    started = np.flatnonzero(finite.any(axis=1))
    if not len(started):
        raise ComputeError("empty", "公式能执行，但没有得到任何有效数值。")
    warmup = int(started[0])
    coverage = float((finite & tradable)[warmup:].sum() / max(tradable[warmup:].sum(), 1))
    spread = np.nanmax(np.where(finite, matrix, -np.inf), axis=1) - np.nanmin(np.where(finite, matrix, np.inf), axis=1)
    if not (spread[warmup:] > 1e-12).any():
        raise ComputeError("constant", "同一天所有股票的因子值都相同，无法排序。")

    dates = panel.index.levels[0]
    cut = int(len(dates) * 0.7)
    future = panel.index.get_level_values("date") > dates[cut]
    altered = panel.copy()
    numeric = [c for c in panel.columns if c != "industry"]
    rng = np.random.default_rng(0)
    altered.loc[future, numeric] = altered.loc[future, numeric].to_numpy(float) * rng.uniform(0.2, 5, (int(future.sum()), len(numeric)))
    again = wide(evaluate_formula(formula, altered))[: cut + 1]
    before = matrix[: cut + 1]
    same = np.array_equal(np.isfinite(again), np.isfinite(before)) and np.allclose(again, before, rtol=1e-9, atol=1e-9, equal_nan=True)
    if not same:
        raise ComputeError("leakage", f"改动 {dates[cut]:%Y-%m-%d} 之后的数据，之前的因子值也变了，说明公式用到了未来信息。")
    if coverage < min_coverage:
        raise ComputeError("coverage", f"有效覆盖率只有 {coverage:.0%}，低于 {min_coverage:.0%}。")
    return matrix, {"coverage": coverage, "warmup_days": warmup, "leakage_cut": f"{dates[cut]:%Y-%m-%d}"}


def factor_values(formula: str, panel: pd.DataFrame, spec: EvalSpec) -> tuple[np.ndarray, dict]:
    """The factor as it will be ranked, after removing the exposures the plan names."""
    matrix, computed = compute_factor(formula, panel, spec.min_coverage)
    if not spec.neutral:
        return matrix, computed
    known = exposures(panel)
    absent = [NEUTRAL[k][0] for k in spec.neutral if k not in known]
    if absent:
        raise ComputeError("neutral", f"该数据不含{'、'.join(absent)}字段，无法进行中性化。")
    before = np.isfinite(matrix)
    matrix = neutralise(matrix, known, spec.neutral)
    kept = float(np.isfinite(matrix).sum() / max(before.sum(), 1))
    if kept < spec.min_coverage:
        raise ComputeError("neutral", f"中性化后仅保留 {kept:.0%} 的因子值，低于 {spec.min_coverage:.0%}。通常因行业或市值缺失较多，或股票数量相对行业数量过少。")
    computed["coverage"] *= kept
    return matrix, computed


def split_dates(days: int, spec: EvalSpec) -> tuple[slice, slice]:
    """In-sample and out-of-sample rows with a gap between them.

    A label at day t uses prices up to t+1+horizon. In-sample stops early enough
    that none of its labels touch an out-of-sample day.
    """
    boundary = int(days * spec.in_sample)
    return slice(0, max(boundary - spec.horizon - 1, 0)), slice(boundary, days)


def measure(matrix: np.ndarray, label: np.ndarray, rows: slice, direction: int, spec: EvalSpec,
            controls: dict[str, np.ndarray] | None = None) -> dict:
    """Statistics for one segment. ``direction`` is +1 or -1, fixed before looking.

    ``controls`` are the single conditions a combined formula is built from. Each is
    removed on its own; the weakest remainder says whether combining was worth it.
    """
    factor, future = matrix[rows], label[rows]
    minimum = min(spec.min_assets, 5)
    ic = m.row_correlation(factor, future, minimum)
    rank_ic = m.rank_correlation(factor, future, minimum)
    seen = rank_ic[np.isfinite(rank_ic)]
    std = float(seen.std(ddof=1)) if len(seen) > 1 else math.nan
    mean = float(seen.mean()) if len(seen) else math.nan
    t = m.newey_west_t(rank_ic, spec.horizon)
    means, gap = m.group_returns(factor, future, spec.groups)
    result = {
        "days": int(len(seen)),
        "assets": int(np.median((np.isfinite(factor) & np.isfinite(future)).sum(axis=1)[np.isfinite(rank_ic)])) if len(seen) else 0,
        "ic": float(np.nanmean(ic)) if np.isfinite(ic).any() else math.nan,
        "rank_ic": mean, "rank_ic_std": std, "icir": mean / std if std else math.nan,
        "t": t, "p": m.upper_tail(direction * t),
        "hit_rate": float((direction * seen > 0).mean()) if len(seen) else math.nan,
        # Relative to the average group, so a rising or falling market does not colour the bars.
        "group_excess": [v - float(np.nanmean(means)) for v in means] if np.isfinite(means).any() else means, "group_gap": float(np.nanmean(gap)) if np.isfinite(gap).any() else math.nan,
        "monotonicity": m.monotonicity(means),
    }
    remainders = []
    for name, values in (controls or {}).items():
        extra = m.rank_correlation(m.residual_ranks(factor, [values[rows]]), future, minimum)
        extra_t = m.newey_west_t(extra, spec.horizon)
        remainders.append({
            "without": name, "rank_ic": float(np.nanmean(extra)) if np.isfinite(extra).any() else math.nan,
            "t": extra_t, "p": m.upper_tail(direction * extra_t),
        })
    if remainders:
        result["increments"] = remainders
    return result


def judge(inside: dict, open_outside, direction: int, spec: EvalSpec, *, trials: int,
          correlation: tuple[float, str], complexity: float) -> tuple[str, list[dict], dict | None]:
    """Apply the gate. Returns verdict, every check with its numbers, and out-of-sample."""
    checks: list[dict] = []

    def add(key: str, label: str, ok: bool, value: str, need: str) -> bool:
        checks.append({"id": key, "label": label, "passed": bool(ok), "value": value, "need": need})
        return bool(ok)

    def num(x: float, digits: int = 3) -> str:
        return "无法计算" if x is None or math.isnan(x) else f"{x:+.{digits}f}"

    enough = add("sample", "样本足够", inside["assets"] >= spec.min_assets and inside["days"] >= spec.min_days_in,
                 f"每日约 {inside['assets']} 个标的，样本内 {inside['days']} 日", f"≥ {spec.min_assets} 个标的，≥ {spec.min_days_in} 日")
    signed = direction * inside["rank_ic"]
    limit = spec.alpha / max(trials, 1)
    passed = [
        add("direction", "方向与假设一致", signed > 0, f"RankIC {num(inside['rank_ic'])}", "为正" if direction > 0 else "为负"),
        add("strength", "强度", signed >= spec.min_rank_ic, f"沿假设方向 {num(signed)}", f"≥ {spec.min_rank_ic}"),
        add("significance", "排除偶然", inside["p"] <= limit, f"{p_text(inside['p'])}（t = {inside['t']:.2f}）",
            f"≤ {limit:.4f}，即 {spec.alpha} ÷ {trials} 次尝试"),
        add("redundancy", "不与已通过因子重复", correlation[0] <= spec.max_correlation,
            f"最高 {correlation[0]:.2f}" + (f"（{correlation[1]}）" if correlation[1] else ""), f"≤ {spec.max_correlation}"),
        add("complexity", "复杂度", complexity <= spec.max_complexity, f"{complexity:g}", f"≤ {spec.max_complexity:g}"),
    ]
    if inside.get("increments"):
        weakest = max(inside["increments"], key=lambda r: 1.0 if math.isnan(r["p"]) else r["p"])
        passed.append(add("increment", "比单个条件多出信息", weakest["p"] <= spec.alpha,
                          f"剔除“{weakest['without']}”后 RankIC {num(weakest['rank_ic'])}，{p_text(weakest['p'])}", f"p ≤ {spec.alpha}"))
    if not all(passed):
        return ("failed" if enough else "insufficient"), checks, None
    outside = open_outside()
    if not add("out_sample_size", "样本外天数", outside["days"] >= spec.min_days_out, f"{outside['days']} 日", f"≥ {spec.min_days_out} 日"):
        enough = False
    held = add("out_sample", "样本外仍成立", outside["p"] <= spec.alpha and direction * outside["rank_ic"] > 0,
               f"RankIC {num(outside['rank_ic'])}，{p_text(outside['p'])}", f"方向一致且 p ≤ {spec.alpha}")
    if not enough:
        return "insufficient", checks, outside
    return ("passed" if held else "failed"), checks, outside


def after_cost(matrix: np.ndarray, label: np.ndarray, rows: slice, direction: int, spec: EvalSpec) -> dict:
    """What the favoured fifth earns over the average, before and after trading costs.

    The group is rebuilt every ``holding`` days. Replacing a share ``turnover`` of it
    means selling that share and buying the same amount, so the cost is paid twice.
    A description only: no check reads these numbers.
    """
    favoured, future = direction * matrix[rows], label[rows]
    means, _ = m.group_returns(favoured, future, spec.groups)
    gross = means[-1] - float(np.nanmean(means)) if np.isfinite(means).any() else math.nan
    turnover = m.top_group_turnover(favoured, spec.groups, spec.holding)
    return {"gross": gross, "turnover": turnover, "net": gross - 2 * spec.cost * turnover,
            "break_even": gross / (2 * turnover) if turnover > 0 else math.nan}


def decay(matrix: np.ndarray, panel: pd.DataFrame, spec: EvalSpec) -> list[dict]:
    """In-sample RankIC at other horizons, to see how fast the signal fades. Never out-of-sample."""
    found = []
    for horizon in HORIZONS:
        rows, _ = split_dates(len(matrix), replace(spec, horizon=horizon, skip=0))
        daily = m.rank_correlation(matrix[rows], label_matrix(panel, horizon)[rows], min(spec.min_assets, 5))
        found.append({"horizon": horizon, "rank_ic": float(np.nanmean(daily)) if np.isfinite(daily).any() else math.nan})
    return found


def regressions(matrix: np.ndarray, label: np.ndarray, rows: slice, spec: EvalSpec, controls: dict[str, np.ndarray], known: dict[str, np.ndarray]) -> list[dict]:
    """Fama-MacBeth with the factor alone, then with every control the data allows. Not part of the verdict."""
    models = [fama_macbeth(label[rows], {"因子": matrix[rows]}, spec.horizon)]
    others = {name: values[rows] for name, values in controls.items()}
    if "size" in known:
        others["对数市值"] = known["size"][rows]
    industry = known["industry"][rows] if "industry" in known else None
    if others or industry is not None:
        models.append(fama_macbeth(label[rows], {"因子": matrix[rows], **others}, spec.horizon, industry))
    return [model for model in models if model]


def by_quarter(daily: np.ndarray, dates: pd.DatetimeIndex, boundary: int) -> list[dict]:
    """Average daily RankIC per calendar quarter, for the days that were opened."""
    frame = pd.DataFrame({"ic": daily, "quarter": dates[: len(daily)].to_period("Q"), "outside": np.arange(len(daily)) >= boundary})
    seen = frame.dropna(subset=["ic"]).groupby(["quarter", "outside"])["ic"].agg(["mean", "size"])
    return [{"quarter": f"{q.year} Q{q.quarter}", "outside": bool(out), "days": int(row["size"]), "rank_ic": float(row["mean"])}
            for (q, out), row in seen.iterrows() if row["size"] >= 10]


def label_matrix(panel: pd.DataFrame, horizon: int, skip: int = 0) -> np.ndarray:
    return wide(forward_return(panel, horizon, skip))


def mean_rank_correlation(a: np.ndarray, b: np.ndarray, rows: slice) -> float:
    """Average same-day rank correlation between two factors, in absolute value."""
    values = m.rank_correlation(a[rows], b[rows])
    return abs(float(np.nanmean(values))) if np.isfinite(values).any() else 0.0


def evaluate(formula: str, panel: pd.DataFrame, direction: int, spec: EvalSpec, *, label: np.ndarray | None = None,
             controls: dict[str, str] | None = None, peers: list[tuple[str, np.ndarray]] | None = None, trials: int = 1, sealed: bool = False) -> dict:
    """Compute, measure and judge one formula. ``sealed`` measures in-sample only and gives no verdict."""
    label = label_matrix(panel, spec.horizon, spec.skip) if label is None else label
    matrix, computed = factor_values(formula, panel, spec)
    control_values = {name: factor_values(text, panel, replace(spec, min_coverage=0.0))[0] for name, text in (controls or {}).items()}
    rows_in, rows_out = split_dates(len(matrix), spec)
    inside = measure(matrix, label, rows_in, direction, spec, control_values)
    nearest = max(((mean_rank_correlation(matrix, values, rows_in), name) for name, values in peers or []), default=(0.0, ""))
    complexity = formula_complexity(formula)
    verdict, checks, outside = ("control", [], None) if sealed else judge(
        inside, lambda: measure(matrix, label, rows_out, direction, spec, control_values), direction, spec,
        trials=trials, correlation=nearest, complexity=complexity,
    )
    segments = {"in_sample": rows_in, "out_sample": None if outside is None else rows_out}
    portfolio = regression = None
    if not sealed:
        opens, dates, known = wide(panel["open"]), panel.index.levels[0], exposures(panel)
        portfolio = {name: rows and backtest(matrix, opens, rows, direction, spec, dates) for name, rows in segments.items()}
        regression = {name: rows and regressions(matrix, label, rows, spec, control_values, known) for name, rows in segments.items()}
    shown = slice(0, rows_in.stop) if outside is None else slice(0, len(matrix))
    daily = m.rank_correlation(matrix[shown], label[shown])
    if outside is not None:
        daily[rows_in.stop : rows_out.start] = np.nan
    return {
        "matrix": matrix, "verdict": verdict, "checks": checks, "in_sample": inside, "out_sample": outside,
        "daily_rank_ic": daily, "coverage": computed["coverage"], "warmup_days": computed["warmup_days"],
        "leakage_cut": computed["leakage_cut"], "turnover": m.top_group_turnover(matrix[shown], spec.groups),
        "after_cost": {"in_sample": after_cost(matrix, label, rows_in, direction, spec),
                       "out_sample": None if outside is None else after_cost(matrix, label, rows_out, direction, spec)},
        "portfolio": portfolio, "regression": regression,
        "decay": decay(matrix, panel, spec), "quarters": by_quarter(daily, panel.index.levels[0], rows_out.start),
        "max_correlation": nearest[0], "nearest": nearest[1], "complexity": complexity, "trials": trials,
    }
