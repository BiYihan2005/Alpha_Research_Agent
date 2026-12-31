"""Static checks for the factor DSL.

A formula is data, never code. It is parsed with ``ast.parse`` only to obtain a
tree; every node must match the small grammar below before the interpreter in
``parser.py`` is allowed to walk it.

Two rules matter more than the rest:

* a window must be a positive integer *literal*. ``ts_delay(close, -5)`` reads
  the price five days in the future, so it is rejected here as look-ahead.
* arguments are positional and typed. A window cannot be an expression, a field
  or a string, and an expression argument cannot be an operator name.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable

from alpha_agent.dsl.operator_registry import UnsupportedOperatorError, get_operator

ALLOWED_VARIABLES = {
    "open", "high", "low", "close", "volume", "amount", "vwap",
    "return", "returns", "market_cap", "industry",
}
GROUP_VARIABLES = {"industry"}

MAX_LENGTH = 400
MAX_NODES = 120
MAX_DEPTH = 14
MAX_WINDOW = 120
MAX_CONSTANT = 1e6
MAX_EXPONENT = 4

# Smallest window for which the statistic is defined.
MIN_WINDOW = {"ts_delay": 1, "ts_delta": 1, "ts_corr": 3, "ts_covariance": 3}
BINARY = (ast.Add, ast.Sub, ast.Mult, ast.Div)


class FormulaError(ValueError):
    """A formula broke one rule. ``kind`` is stable, ``message`` is for people."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


def normalize_formula(formula: str) -> str:
    """``return`` is a Python keyword, so it is parsed under the name ``returns``."""
    return re.sub(r"\breturn\b", "returns", formula)


def argument_kinds(signature: str) -> list[str]:
    """Derive argument types from the parameter names in the registry signature."""
    inside = signature[signature.index("(") + 1 : signature.rindex(")")]
    names = [part.split("=")[0].strip() for part in inside.split(",") if part.strip()]
    special = {"d": "window", "a": "exponent", "limit": "fraction", "group": "group"}
    return [special.get(name, "expression") for name in names]


def literal_number(node: ast.AST) -> float | None:
    """Return the value of a (possibly signed) numeric literal, else ``None``."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = literal_number(node.operand)
        return None if value is None else (-value if isinstance(node.op, ast.USub) else value)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    return None


class _Checker:
    def __init__(self, extra: Iterable[str] = ()) -> None:
        self.allowed = ALLOWED_VARIABLES | set(extra)
        self.operators: set[str] = set()
        self.variables: set[str] = set()
        self.nodes = 0

    def expression(self, node: ast.AST, depth: int = 1) -> None:
        self.nodes += 1
        if depth > MAX_DEPTH or self.nodes > MAX_NODES:
            raise FormulaError("too_complex", f"公式过于复杂（最多 {MAX_DEPTH} 层、{MAX_NODES} 个节点）。")
        if isinstance(node, ast.Constant):
            if type(node.value) not in (int, float):
                raise FormulaError("constant", "公式里只能出现数字常量，不能出现字符串或布尔值。")
            if not abs(node.value) <= MAX_CONSTANT:
                raise FormulaError("constant", f"常量绝对值不能超过 {MAX_CONSTANT:g}。")
        elif isinstance(node, ast.Name):
            self.variable(node.id)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            self.expression(node.operand, depth + 1)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, BINARY):
            self.expression(node.left, depth + 1)
            self.expression(node.right, depth + 1)
        elif isinstance(node, ast.Call):
            self.call(node, depth)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            raise FormulaError("syntax", "不支持 **，请使用 signed_power(x, a)，指数须为数字且不超过 4。")
        else:
            raise FormulaError("syntax", f"不支持的语法：{type(node).__name__}。只允许四则运算、字段和已登记的算子。")

    def variable(self, name: str) -> None:
        if name in GROUP_VARIABLES:
            raise FormulaError("argument_type", f"{name} 是分组字段，只能作为 group_* 算子的第二个参数。")
        if name not in self.allowed:
            hint = "它是算子，需要带括号和参数。" if get_operator(name) else "当前数据没有该字段。如为自有数据，请先在“数据与接口”页导入。"
            raise FormulaError("unknown_field", f"未知字段 {name}：{hint}")
        self.variables.add("return" if name == "returns" else name)

    def call(self, node: ast.Call, depth: int) -> None:
        if not isinstance(node.func, ast.Name):
            raise FormulaError("syntax", "只能直接调用已登记的算子，不能访问属性或方法。")
        name = node.func.id
        spec = get_operator(name)
        if spec is None:
            raise FormulaError("unknown_operator", f"未登记的算子：{name}。")
        if not spec.implemented:
            raise FormulaError("unsupported_operator", f"算子 {name} 只有登记信息，本地引擎尚未实现。")
        if node.keywords or any(isinstance(arg, ast.Starred) for arg in node.args):
            raise FormulaError("signature", f"{name} 只接受按位置传入的参数，写法为 {spec.signature}。")
        if not spec.min_args <= len(node.args) <= spec.max_args:
            raise FormulaError("signature", f"{name} 的参数个数不对，应为 {spec.signature}，实际传入 {len(node.args)} 个。")
        self.operators.add(spec.name)
        for kind, arg in zip(argument_kinds(spec.signature), node.args):
            if kind == "expression":
                self.expression(arg, depth + 1)
            elif kind == "group":
                if not (isinstance(arg, ast.Name) and arg.id in GROUP_VARIABLES):
                    raise FormulaError("argument_type", f"{name} 的分组参数只能是 industry。")
                self.variables.add(arg.id)
            else:
                self.number(spec.name, kind, literal_number(arg))

    @staticmethod
    def number(name: str, kind: str, value: float | None) -> None:
        if kind == "window":
            low = MIN_WINDOW.get(name, 2)
            if value is not None and value < 0:
                raise FormulaError("look_ahead", f"{name} 的窗口是 {value:g}。负窗口会读取未来数据，属于时间泄漏。")
            if type(value) is not int or not low <= value <= MAX_WINDOW:
                raise FormulaError("window", f"{name} 的窗口必须是 {low} 到 {MAX_WINDOW} 之间的整数。")
        elif kind == "exponent" and (value is None or not 0 < value <= MAX_EXPONENT):
            raise FormulaError("argument_type", f"{name} 的指数须为 0 到 {MAX_EXPONENT} 之间的数字。")
        elif kind == "fraction" and (value is None or not 0 <= value < 0.5):
            raise FormulaError("argument_type", f"{name} 的截尾比例须在 0 到 0.5 之间。")


def parse_formula(formula: str, extra: Iterable[str] = ()) -> tuple[ast.expr, _Checker]:
    """Parse and check a formula, or raise :class:`FormulaError`.

    ``extra`` names the custom fields of the dataset in use. They are plain data columns.
    """
    if not isinstance(formula, str) or not formula.strip():
        raise FormulaError("syntax", "公式为空。")
    if len(formula) > MAX_LENGTH:
        raise FormulaError("too_complex", f"公式长度不能超过 {MAX_LENGTH} 个字符。")
    try:
        tree = ast.parse(normalize_formula(formula.strip()), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        raise FormulaError("syntax", "公式语法不完整，请检查括号、逗号和运算符。") from exc
    checker = _Checker(extra)
    checker.expression(tree)
    if not checker.variables - GROUP_VARIABLES:
        raise FormulaError("no_field", "公式没有使用任何行情字段，对所有股票都一样，无法排序。")
    return tree, checker


def validate_formula(formula: str, extra: Iterable[str] = ()) -> dict:
    """Return legality only. A legal formula may still be useless or uncomputable."""
    try:
        _, checker = parse_formula(formula, extra)
    except FormulaError as exc:
        return {"ok": False, "error": str(exc), "error_type": exc.kind, "used_operators": [], "used_variables": []}
    return {
        "ok": True, "error": None, "error_type": None,
        "used_operators": sorted(checker.operators), "used_variables": sorted(checker.variables),
    }


__all__ = ["ALLOWED_VARIABLES", "FormulaError", "UnsupportedOperatorError", "normalize_formula", "parse_formula", "validate_formula"]
