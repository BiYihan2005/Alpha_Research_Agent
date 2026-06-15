"""Formula complexity scoring."""

from __future__ import annotations

import ast

from alpha_agent.dsl.validator import normalize_formula


class ComplexityVisitor(ast.NodeVisitor):
    """Count function calls, arithmetic operators, and window-like constants."""

    def __init__(self) -> None:
        self.score = 0.0

    def visit_Call(self, node: ast.Call) -> None:
        self.score += 1
        for arg in node.args[1:]:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, (int, float)):
                self.score += 0.5
        self.generic_visit(node)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        self.score += 1
        self.generic_visit(node)

    def visit_UnaryOp(self, node: ast.UnaryOp) -> None:
        self.score += 1
        self.generic_visit(node)


def formula_complexity(formula: str) -> float:
    """Calculate a lightweight formula complexity score."""
    tree = ast.parse(normalize_formula(formula), mode="eval")
    visitor = ComplexityVisitor()
    visitor.visit(tree)
    return visitor.score
