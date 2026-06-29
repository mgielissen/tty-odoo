"""Safe evaluation of Odoo view modifier expressions.

Odoo 18 expresses modifiers (``invisible``, ``readonly``, ``required``,
``column_invisible``) as Python expressions over field names, e.g.::

    invisible="state != 'draft'"
    invisible="state not in ('sent', 'sale') or not id"
    column_invisible="True"

We evaluate these with the ``ast`` module in a heavily restricted environment:
only constants, names (looked up in the record context), comparisons, boolean
operators and simple arithmetic. Unknown names fall back to ``False`` (just as
Odoo treats an empty field as falsy). On a parse error :func:`evaluate` returns
the sentinel :data:`ERROR` so the caller can pick a safe default.
"""

from __future__ import annotations

import ast
import operator
from typing import Any

ERROR = object()  #: sentinel: expression could not be evaluated safely

_CMP = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
}
_BIN = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}
_UNARY = {ast.Not: operator.not_, ast.USub: operator.neg, ast.UAdd: operator.pos}


def evaluate(expr: Any, context: dict | None = None) -> Any:
    """Evaluate ``expr`` against ``context``. Returns the value or :data:`ERROR`."""
    if expr is None:
        return None
    if isinstance(expr, bool):
        return expr
    text = str(expr).strip()
    if text == "":
        return False
    try:
        tree = ast.parse(text, mode="eval")
        return _eval(tree.body, context or {})
    except Exception:
        return ERROR


def truthy(expr: Any, context: dict | None = None, default: bool = False) -> bool:
    """Boolean evaluation, returning ``default`` on an error/unknown expression."""
    value = evaluate(expr, context)
    if value is ERROR:
        return default
    return bool(value)


def _eval(node: ast.AST, ctx: dict) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        # Unknown field name => False (empty/falsy), just like Odoo.
        return ctx.get(node.id, False)
    if isinstance(node, ast.Attribute):
        base = _eval(node.value, ctx)
        if isinstance(base, dict):
            return base.get(node.attr, False)
        return getattr(base, node.attr, False)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand, ctx))
    if isinstance(node, ast.BoolOp):
        values = [_eval(v, ctx) for v in node.values]
        if isinstance(node.op, ast.And):
            result: Any = True
            for v in values:
                if not v:
                    return v
                result = v
            return result
        result = False
        for v in values:
            if v:
                return v
            result = v
        return result
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        return _BIN[type(node.op)](_eval(node.left, ctx), _eval(node.right, ctx))
    if isinstance(node, ast.Compare):
        left = _eval(node.left, ctx)
        for op, comparator in zip(node.ops, node.comparators):
            right = _eval(comparator, ctx)
            func = _CMP.get(type(op))
            if func is None:
                raise ValueError("unsupported comparison")
            if not func(left, right):
                return False
            left = right
        return True
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return [_eval(e, ctx) for e in node.elts]
    if isinstance(node, ast.IfExp):
        return _eval(node.body, ctx) if _eval(node.test, ctx) else _eval(node.orelse, ctx)
    raise ValueError(f"unsupported node type: {type(node).__name__}")
