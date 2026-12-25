"""Deterministic AST hashing, depth calculation, symbol collection, and matrix bounds."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    DerivativeNode,
    EquationNode,
    EvalBoundsNode,
    ExprNode,
    FactorialNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    LimitNode,
    MatrixNode,
    NumberNode,
    PartialDerivNode,
    QuantityNode,
    SeriesNode,
    SolutionSetNode,
    SqrtNode,
    SymbolNode,
    SystemNode,
    TransformNode,
    UnaryOpNode,
    UnitNode,
    VectorNode,
    VectorOpNode,
    VectorTupleNode,
)


def _node_to_canonical_data(node: ExprNode) -> dict[str, Any]:
    if isinstance(node, NumberNode):
        return {"t": "num", "v": node.value}
    if isinstance(node, SymbolNode):
        return {"t": "sym", "n": node.name}
    if isinstance(node, ConstantNode):
        return {"t": "const", "n": node.name}
    if isinstance(node, UnaryOpNode):
        return {"t": "un", "op": node.op, "x": _node_to_canonical_data(node.operand)}
    if isinstance(node, BinaryOpNode):
        return {
            "t": "bin",
            "op": node.op,
            "l": _node_to_canonical_data(node.left),
            "r": _node_to_canonical_data(node.right),
        }
    if isinstance(node, FracNode):
        return {
            "t": "frac",
            "n": _node_to_canonical_data(node.numerator),
            "d": _node_to_canonical_data(node.denominator),
        }
    if isinstance(node, SqrtNode):
        return {
            "t": "sqrt",
            "x": _node_to_canonical_data(node.radicand),
            "idx": _node_to_canonical_data(node.index) if node.index else None,
        }
    if isinstance(node, FuncCallNode):
        return {
            "t": "fn",
            "n": node.name,
            "sub": node.subscript,
            "a": [_node_to_canonical_data(arg) for arg in node.args],
        }
    if isinstance(node, IntegralNode):
        return {
            "t": "int",
            "f": _node_to_canonical_data(node.integrand),
            "v": node.variable,
            "lo": _node_to_canonical_data(node.lower) if node.lower else None,
            "hi": _node_to_canonical_data(node.upper) if node.upper else None,
        }
    if isinstance(node, EvalBoundsNode):
        return {
            "t": "eval_b",
            "f": _node_to_canonical_data(node.expr),
            "v": node.variable,
            "lo": _node_to_canonical_data(node.lower),
            "hi": _node_to_canonical_data(node.upper),
        }
    if isinstance(node, DerivativeNode):
        return {
            "t": "deriv",
            "f": _node_to_canonical_data(node.expr),
            "v": node.variable,
            "ord": node.order,
            "p": node.partial,
        }
    if isinstance(node, LimitNode):
        return {
            "t": "lim",
            "f": _node_to_canonical_data(node.expr),
            "v": node.variable,
            "to": _node_to_canonical_data(node.target),
            "dir": node.direction,
        }
    if isinstance(node, TransformNode):
        return {"t": "xf", "k": node.kind, "f": _node_to_canonical_data(node.expr)}
    if isinstance(node, MatrixNode):
        return {
            "t": "mat",
            "d": node.delimiter,
            "r": [[_node_to_canonical_data(cell) for cell in row] for row in node.rows],
        }
    if isinstance(node, VectorNode):
        return {"t": "vec", "n": node.name}
    if isinstance(node, VectorOpNode):
        return {"t": "vop", "k": node.kind, "x": _node_to_canonical_data(node.operand)}
    if isinstance(node, UnitNode):
        return {"t": "unit", "u": node.text}
    if isinstance(node, QuantityNode):
        return {
            "t": "qty",
            "x": _node_to_canonical_data(node.expr),
            "u": _node_to_canonical_data(node.unit),
        }
    if isinstance(node, EquationNode):
        return {
            "t": "eq",
            "rel": node.relation,
            "l": _node_to_canonical_data(node.lhs),
            "r": _node_to_canonical_data(node.rhs),
        }
    if isinstance(node, SeriesNode):
        return {
            "t": "ser",
            "f": _node_to_canonical_data(node.term),
            "v": node.variable,
            "lo": _node_to_canonical_data(node.lower),
            "hi": _node_to_canonical_data(node.upper),
        }
    if isinstance(node, SystemNode):
        return {
            "t": "sys",
            "eqs": [_node_to_canonical_data(eq) for eq in node.equations],
        }
    if isinstance(node, FactorialNode):
        return {"t": "fact", "x": _node_to_canonical_data(node.operand)}
    if isinstance(node, PartialDerivNode):
        return {
            "t": "pderiv",
            "f": _node_to_canonical_data(node.expr),
            "vars": list(node.variables),
        }
    if isinstance(node, VectorTupleNode):
        return {
            "t": "vtuple",
            "c": [_node_to_canonical_data(c) for c in node.components],
        }
    if isinstance(node, SolutionSetNode):
        return {
            "t": "solset",
            "v": node.variable,
            "k": node.kind,
            "lx": node.latex_repr,
            "s": [_node_to_canonical_data(s) for s in node.solutions],
        }
    raise TypeError(f"Unsupported AST node: {type(node)!r}")


def ast_hash(node: ExprNode) -> str:
    """Return a deterministic SHA-256 hex digest independent of PYTHONHASHSEED."""
    payload = json.dumps(
        _node_to_canonical_data(node),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def ast_depth(node: ExprNode) -> int:
    """Compute maximum tree nesting depth (leaves have depth 1)."""
    children = _iter_children(node)
    if not children:
        return 1
    return 1 + max(ast_depth(child) for child in children)


def collect_symbols(node: ExprNode) -> set[str]:
    """Collect all unique variable/vector symbols appearing in the AST."""
    symbols: set[str] = set()
    if isinstance(node, (SymbolNode, VectorNode)):
        symbols.add(node.name)
    elif isinstance(node, PartialDerivNode):
        symbols.update(node.variables)
    elif isinstance(node, (IntegralNode, EvalBoundsNode, DerivativeNode, LimitNode, SeriesNode)):
        symbols.add(node.variable)
    for child in _iter_children(node):
        symbols.update(collect_symbols(child))
    return symbols


def max_matrix_dims(node: ExprNode) -> tuple[int, int]:
    """Return the maximum (rows, cols) observed across all MatrixNode descendants."""
    max_r = 0
    max_c = 0
    if isinstance(node, MatrixNode):
        max_r = len(node.rows)
        max_c = max((len(row) for row in node.rows), default=0)
    for child in _iter_children(node):
        cr, cc = max_matrix_dims(child)
        if cr > max_r:
            max_r = cr
        if cc > max_c:
            max_c = cc
    return (max_r, max_c)


def _iter_children(node: ExprNode) -> list[ExprNode]:
    if isinstance(node, (NumberNode, SymbolNode, ConstantNode, VectorNode, UnitNode)):
        return []
    if isinstance(node, UnaryOpNode):
        return [node.operand]
    if isinstance(node, BinaryOpNode):
        return [node.left, node.right]
    if isinstance(node, FracNode):
        return [node.numerator, node.denominator]
    if isinstance(node, SqrtNode):
        return [node.radicand, node.index] if node.index else [node.radicand]
    if isinstance(node, FuncCallNode):
        return list(node.args)
    if isinstance(node, IntegralNode):
        items: list[ExprNode] = [node.integrand]
        if node.lower is not None:
            items.append(node.lower)
        if node.upper is not None:
            items.append(node.upper)
        return items
    if isinstance(node, EvalBoundsNode):
        return [node.expr, node.lower, node.upper]
    if isinstance(node, (DerivativeNode, PartialDerivNode)):
        return [node.expr]
    if isinstance(node, LimitNode):
        return [node.expr, node.target]
    if isinstance(node, SeriesNode):
        return [node.term, node.lower, node.upper]
    if isinstance(node, TransformNode):
        return [node.expr]
    if isinstance(node, MatrixNode):
        return [cell for row in node.rows for cell in row]
    if isinstance(node, VectorTupleNode):
        return list(node.components)
    if isinstance(node, VectorOpNode):
        return [node.operand]
    if isinstance(node, QuantityNode):
        return [node.expr, node.unit]
    if isinstance(node, EquationNode):
        return [node.lhs, node.rhs]
    if isinstance(node, SystemNode):
        return list(node.equations)
    if isinstance(node, FactorialNode):
        return [node.operand]
    if isinstance(node, SolutionSetNode):
        return list(node.solutions)
    return []
