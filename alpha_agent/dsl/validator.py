"""Formula validation based on Python AST allowlists."""

from __future__ import annotations

import ast
import re

from alpha_agent.dsl.operator_registry import UnsupportedOperatorError, get_operator

ALLOWED_VARIABLES = {
    "open",
    "high",
    "low",
    "close",
    "volume",
    "amount",
    "vwap",
    "return",
    "returns",
    "market_cap",
    "industry",
}
BLOCKED_CALLS = {"__import__", "open", "exec", "eval", "os", "sys", "subprocess", "globals", "locals"}
BLOCKED_NAMES = {"__import__", "exec", "eval", "os", "sys", "subprocess", "globals", "locals"}


def normalize_formula(formula: str) -> str:
    """Map DSL names that conflict with Python syntax into safe aliases."""
    return re.sub(r"\breturn\b", "returns", formula)


class FormulaValidator(ast.NodeVisitor):
    """Reject expressions outside the small factor DSL."""

    allowed_nodes = (
        ast.Expression,
        ast.Call,
        ast.Name,
        ast.Load,
        ast.Constant,
        ast.BinOp,
        ast.UnaryOp,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Pow,
        ast.USub,
        ast.UAdd,
        ast.Mod,
    )

    def __init__(self) -> None:
        self.used_operators: set[str] = set()
        self.used_variables: set[str] = set()
        self.error: str | None = None
        self.error_type: str | None = None

    def generic_visit(self, node: ast.AST) -> None:
        if not isinstance(node, self.allowed_nodes):
            self.error = f"Unsupported syntax: {type(node).__name__}"
            return
        super().generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if not isinstance(node.func, ast.Name):
            self.error = "Only direct function calls are allowed."
            return
        name = node.func.id
        if name in BLOCKED_CALLS:
            self.error = f"Operator not allowed: {name}"
            return
        spec = get_operator(name)
        if spec is None:
            self.error = f"Operator not allowed or unknown: {name}"
            return
        if not spec.implemented:
            self.error = f"Unsupported operator in local V0.5 engine: {name}"
            self.error_type = "unsupported_operator"
            return
        supplied = len(node.args) + len(node.keywords)
        if supplied < spec.min_args or supplied > spec.max_args:
            self.error = f"Invalid argument count for {name}: expected {spec.signature}, got {supplied} args"
            self.error_type = "signature"
            return
        self.used_operators.add(spec.name)
        for arg in node.args:
            self.visit(arg)
        for keyword in node.keywords:
            self.visit(keyword.value)

    def visit_Name(self, node: ast.Name) -> None:
        name = node.id
        if name in BLOCKED_NAMES:
            self.error = f"Blocked name: {name}"
            return
        if get_operator(name):
            return
        if name not in ALLOWED_VARIABLES:
            self.error = f"Variable not allowed: {name}"
            return
        self.used_variables.add(name)


def validate_formula(formula: str) -> dict:
    """Return validation status and discovered names."""
    try:
        tree = ast.parse(normalize_formula(formula), mode="eval")
    except SyntaxError as exc:
        return {"ok": False, "error": str(exc), "used_operators": [], "used_variables": []}
    validator = FormulaValidator()
    validator.visit(tree)
    return {
        "ok": validator.error is None,
        "error": validator.error,
        "error_type": validator.error_type,
        "used_operators": sorted(validator.used_operators),
        "used_variables": sorted(validator.used_variables),
    }


__all__ = ["ALLOWED_VARIABLES", "UnsupportedOperatorError", "normalize_formula", "validate_formula"]
