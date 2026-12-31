"""Evaluate a checked formula by walking its tree. There is no ``eval`` here."""

from __future__ import annotations

import ast
from collections.abc import Iterable

import numpy as np
import pandas as pd

from alpha_agent.dsl.aliases import canonical_operator_name
from alpha_agent.dsl.operators import OPERATORS
from alpha_agent.dsl.validator import FormulaError, literal_number, parse_formula


def evaluate_formula(formula: str, data: pd.DataFrame) -> pd.Series:
    """Evaluate a formula on a ``MultiIndex(date, asset)`` panel."""
    tree, checker = parse_formula(formula, () if data is None else data.columns)
    missing = checker.variables - set(data.columns)
    if missing:
        raise FormulaError("missing_column", f"当前数据缺少字段：{'、'.join(sorted(missing))}。")

    def walk(node: ast.AST):
        number = literal_number(node)
        if number is not None:
            return number
        if isinstance(node, ast.Name):
            return data["return" if node.id == "returns" else node.id]
        if isinstance(node, ast.UnaryOp):
            value = walk(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if not isinstance(right, pd.Series):
                return left * np.nan if right == 0 else left / right
            return left / right.replace(0, np.nan)
        arguments = [walk(arg) for arg in node.args]
        # Constants such as ``max(close, 1)`` are fine, but the first input of
        # every operator is a panel column.
        if not isinstance(arguments[0], pd.Series):
            arguments[0] = pd.Series(float(arguments[0]), index=data.index)
        return OPERATORS[canonical_operator_name(node.func.id)](*arguments)

    result = walk(tree)
    return result.astype(float).replace([np.inf, -np.inf], np.nan).reindex(data.index)


def canonical_formula(formula: str, extra: Iterable[str] = ()) -> str:
    """Spelling-independent form used to recognise a formula that was already tested.

    Aliases are resolved, spacing is dropped, and operands of ``+`` and ``*`` are
    sorted, so ``a*b`` and ``b * a`` count as one hypothesis.
    """
    tree, _ = parse_formula(formula, extra)

    def flatten(node: ast.AST, kind: type) -> list[str]:
        if isinstance(node, ast.BinOp) and isinstance(node.op, kind):
            return flatten(node.left, kind) + flatten(node.right, kind)
        return [text(node)]

    def text(node: ast.AST) -> str:
        number = literal_number(node)
        if number is not None:
            return f"{number:g}"
        if isinstance(node, ast.Name):
            return "return" if node.id == "returns" else node.id
        if isinstance(node, ast.UnaryOp):
            inner = text(node.operand)
            return f"neg({inner})" if isinstance(node.op, ast.USub) else inner
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, (ast.Add, ast.Mult)):
                symbol = "+" if isinstance(node.op, ast.Add) else "*"
                return "(" + symbol.join(sorted(flatten(node, type(node.op)))) + ")"
            symbol = "-" if isinstance(node.op, ast.Sub) else "/"
            return f"({text(node.left)}{symbol}{text(node.right)})"
        return f"{canonical_operator_name(node.func.id)}({','.join(text(a) for a in node.args)})"

    return text(tree)
