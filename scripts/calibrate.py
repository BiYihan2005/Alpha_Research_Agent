#!/usr/bin/env python
"""How often are the rules right when the answer is known?

    python scripts/calibrate.py            # 100 fresh markets per scenario, about a minute

Thresholds were chosen on seeds 1000-1019. This script uses 2000 onwards, so the
rates below were not used to choose anything. Two questions are asked:

1. one declared hypothesis, tested once in each kind of market;
2. ten different formulas tried in a market with nothing to find.

The v0.1 gate is re-created here as a baseline: full sample, either sign accepted,
|RankIC| >= 0.01 and |ICIR| >= 0.1.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.scenarios import SCENARIOS, simulate
from alpha_agent.dsl.complexity import formula_complexity
from alpha_agent.evaluation import metrics as m
from alpha_agent.evaluation.protocol import ENGINE_VERSION, EvalSpec, evaluate, label_matrix, wide

VOLUME = "rank(volume / ts_mean(volume, 20))"
WEAK = "(1 - rank(close / ts_delay(close, 5)))"
JOINT = f"{VOLUME} * {WEAK}"
MANY = [
    JOINT, "rank(close / ts_delay(close, 5))", "rank(close / ts_delay(close, 20))", "rank(ts_std_dev(return, 20))",
    "rank(ts_corr(return, volume, 10))", "rank((close - low) / (high - low))", "rank(ts_rank(volume, 20))",
    "rank(open / ts_delay(close, 1))", "rank(ts_mean(volume, 5) / ts_mean(volume, 60))", "rank(close / ts_max(high, 20))",
]


def old_gate(formula: str, panel, matrix: np.ndarray) -> bool:
    close = wide(panel["close"])
    label = np.full_like(close, np.nan)
    label[:-5] = close[5:] / close[:-5] - 1
    daily = m.rank_correlation(matrix, label)
    daily = daily[np.isfinite(daily)]
    mean, spread = daily.mean(), daily.std(ddof=1)
    return bool(np.isfinite(matrix).mean() >= 0.8 and abs(mean) >= 0.01 and abs(mean / spread) >= 0.1 and formula_complexity(formula) <= 12)


def interval(hits: int, n: int) -> list[float]:
    """95% Wilson interval."""
    z, p = 1.96, hits / n
    middle, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((middle - half) / (1 + z * z / n), 3), round((middle + half) / (1 + z * z / n), 3)]


def rate(hits: list[bool]) -> dict:
    return {"hits": int(sum(hits)), "n": len(hits), "ci95": interval(sum(hits), len(hits))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--markets", type=int, default=100)
    parser.add_argument("--first-seed", type=int, default=2000)
    parser.add_argument("--output", default="examples/calibration.json")
    args = parser.parse_args()
    spec, seeds = EvalSpec(), range(args.first_seed, args.first_seed + args.markets)
    result = {"engine": ENGINE_VERSION, "seeds": [seeds[0], seeds[-1]], "formula": JOINT, "spec": spec.to_dict(), "single": {}, "stopped_by": {}}

    for scenario in SCENARIOS:
        new, old, stops, strength = [], [], {}, []
        for seed in seeds:
            panel = load_ohlcv_csv(simulate(scenario, seed))
            out = evaluate(JOINT, panel, -1, spec, controls={"只看成交量": VOLUME, "只看价格": WEAK})
            new.append(out["verdict"] == "passed")
            old.append(old_gate(JOINT, panel, out["matrix"]))
            strength.append(out["in_sample"]["rank_ic"])
            broken = next((c["id"] for c in out["checks"] if not c["passed"]), None)
            if broken:
                stops[broken] = stops.get(broken, 0) + 1
        result["single"][scenario] = {"v0.2": rate(new), "v0.1": rate(old), "mean_in_sample_rank_ic": round(float(np.mean(strength)), 4)}
        result["stopped_by"][scenario] = stops
        print(scenario, result["single"][scenario], stops, flush=True)

    new, old, naive = [], [], []
    for seed in seeds:
        panel = load_ohlcv_csv(simulate("null", seed))
        label = label_matrix(panel, spec.horizon)
        # The direction is declared by coin flip before looking, as nothing is known in advance.
        signs = np.random.default_rng(seed).choice([-1, 1], len(MANY))
        runs = [evaluate(f, panel, int(s), spec, label=label, trials=len(MANY)) for f, s in zip(MANY, signs)]
        new.append(any(r["verdict"] == "passed" for r in runs))
        old.append(any(old_gate(f, panel, r["matrix"]) for f, r in zip(MANY, runs)))
        naive.append(any(r["in_sample"]["p"] <= spec.alpha for r in runs))
    result["ten_formulas_no_effect"] = {"v0.2": rate(new), "v0.1": rate(old), "in_sample_p_only": rate(naive)}
    print("ten formulas, nothing to find:", result["ten_formulas_no_effect"])
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
