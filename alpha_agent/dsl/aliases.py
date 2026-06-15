"""WorldQuant-style operator aliases."""

from __future__ import annotations

ALIASES = {
    "delay": "ts_delay",
    "delta": "ts_delta",
    "ts_std": "ts_std_dev",
    "ts_cov": "ts_covariance",
}


def canonical_operator_name(name: str) -> str:
    """Return canonical registry name for an operator."""
    return ALIASES.get(name, name)
