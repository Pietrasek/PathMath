"""Shared helpers for deterministic algebra rules."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.nodes import (
    BinaryOpNode,
    ExprNode,
    NumberNode,
    SymbolNode,
    UnaryOpNode,
)
from math_engine.context.assumptions import AssumptionContext
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import ConventionProfile, VerificationResult


def extract_exact_int(node: ExprNode) -> int | None:
    if isinstance(node, NumberNode) and "." not in node.value:
        return int(node.value)
    if (
        isinstance(node, UnaryOpNode)
        and node.op == "-"
        and isinstance(node.operand, NumberNode)
        and "." not in node.operand.value
    ):
        return -int(node.operand.value)
    return None


def int_to_node(value: int) -> ExprNode:
    if value < 0:
        return UnaryOpNode(op="-", operand=NumberNode(str(-value)))
    return NumberNode(str(value))


def passed_symbolic() -> VerificationResult:
    return VerificationResult(
        method="symbolic_sympy",
        status="passed",
        numeric_max_error=None,
        dimensional_ok=None,
    )


def format_sympy_latex(expr: object) -> str:
    return str(sp.latex(expr))


def extract_single_var(
    node: ExprNode, assumptions: AssumptionContext, conventions: ConventionProfile
) -> str | None:
    sym = ast_to_sympy(node, assumptions, conventions)
    if sym is None:
        return None
    syms = sorted(sym.free_symbols, key=lambda s: s.name)
    if len(syms) == 1:
        return str(syms[0].name)
    return None


def is_zero(node: ExprNode) -> bool:
    return extract_exact_int(node) == 0


def is_one(node: ExprNode) -> bool:
    return extract_exact_int(node) == 1


def is_simple_var_term(node: ExprNode) -> tuple[int, str, int] | None:
    """Return (coeff, var_name, power) for terms like 3x, -x, x^2, 2x^3, x."""
    if isinstance(node, SymbolNode):
        return (1, node.name, 1)
    if isinstance(node, UnaryOpNode) and node.op == "-":
        inner = is_simple_var_term(node.operand)
        if inner is not None:
            return (-inner[0], inner[1], inner[2])
    if isinstance(node, BinaryOpNode) and node.op == "^":
        exp = extract_exact_int(node.right)
        if isinstance(node.left, SymbolNode) and exp is not None and exp >= 1:
            return (1, node.left.name, exp)
    if isinstance(node, BinaryOpNode) and node.op == "*":
        c_l = extract_exact_int(node.left)
        if c_l is not None:
            t_r = is_simple_var_term(node.right)
            if t_r is not None:
                return (c_l * t_r[0], t_r[1], t_r[2])
        c_r = extract_exact_int(node.right)
        if c_r is not None:
            t_l = is_simple_var_term(node.left)
            if t_l is not None:
                return (c_r * t_l[0], t_l[1], t_l[2])
    return None


def build_var_term(coeff: int, var_name: str, power: int) -> ExprNode:
    if coeff == 0:
        return NumberNode("0")
    if power == 0:
        return int_to_node(coeff)
    base: ExprNode = SymbolNode(var_name)
    var_part: ExprNode = base if power == 1 else BinaryOpNode("^", base, NumberNode(str(power)))
    if coeff == 1:
        return var_part
    if coeff == -1:
        return UnaryOpNode("-", var_part)
    return BinaryOpNode("*", int_to_node(coeff), var_part)
