"""Safe-ish DSL evaluator using AST validation plus restricted eval namespace."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_agent.dsl.operators import OPERATORS
from alpha_agent.dsl.aliases import ALIASES
from alpha_agent.dsl.operator_registry import UnsupportedOperatorError
from alpha_agent.dsl.validator import ALLOWED_VARIABLES, normalize_formula, validate_formula


def evaluate_formula(formula: str, data: pd.DataFrame) -> pd.Series:
    """Evaluate a formula against a MultiIndex(date, asset) DataFrame."""
    validation = validate_formula(formula)
    if not validation["ok"]:
        if validation.get("error_type") == "unsupported_operator":
            raise UnsupportedOperatorError(validation["error"])
        raise ValueError(f"Invalid formula: {validation['error']}")
    namespace = {name: data[name] for name in ALLOWED_VARIABLES if name in data.columns}
    if "return" in data.columns:
        namespace["returns"] = data["return"]
    namespace.update(OPERATORS)
    for alias, canonical in ALIASES.items():
        if canonical in OPERATORS:
            namespace[alias] = OPERATORS[canonical]
    missing = set(validation["used_variables"]) - set(namespace)
    if missing:
        raise ValueError(f"Formula references missing data columns: {sorted(missing)}")
    result = eval(compile(normalize_formula(formula), "<factor_formula>", "eval"), {"__builtins__": {}}, namespace)  # noqa: S307
    if not isinstance(result, pd.Series):
        result = pd.Series(result, index=data.index)
    return result.replace([np.inf, -np.inf], np.nan).sort_index()
