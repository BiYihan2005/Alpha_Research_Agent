"""Quality gate for accepting factors into memory."""

from __future__ import annotations

from math import isfinite


def apply_quality_gate(metrics: dict, config: dict | None = None) -> dict:
    """Mark a factor accepted or rejected and explain failures."""
    cfg = config or {}
    min_valid = cfg.get("min_valid_ratio", 0.8)
    max_corr = cfg.get("max_factor_corr", 0.7)
    max_complexity = cfg.get("max_formula_depth", 12)
    failures = []
    if metrics.get("valid_ratio", 0) < min_valid:
        failures.append(f"valid_ratio < {min_valid}")
    for key, minimum in (("mean_rank_ic_5d", 0.01), ("icir_5d", 0.1)):
        value = metrics.get(key)
        if value is None or not isfinite(value):
            failures.append(f"{key} is missing or non-finite")
        elif abs(value) < minimum:
            failures.append(f"abs({key}) < {minimum}")
    if metrics.get("max_corr_with_existing", 0) > max_corr:
        failures.append(f"max_corr_with_existing > {max_corr}")
    if metrics.get("complexity_score", 999) > max_complexity:
        failures.append(f"complexity_score > {max_complexity}")
    return {"status": "rejected" if failures else "accepted", "failure_reasons": failures}
