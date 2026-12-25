"""Linearity rules for 1D differentiation: sum/difference and constant multiple."""

from __future__ import annotations

from math_engine.ast.hashing import collect_symbols
from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import BinaryOpNode, DerivativeNode, ExprNode, UnaryOpNode
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    replace_first_matching,
)
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import VerificationResult


def _is_const_wrt(node: ExprNode, var: str) -> bool:
    return var not in collect_symbols(node)


def _match_sum(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if (
        isinstance(node, DerivativeNode)
        and not node.partial
        and node.order == 1
        and isinstance(node.expr, BinaryOpNode)
        and node.expr.op in ("+", "-")
    ):
        left_d = DerivativeNode(expr=node.expr.left, variable=node.variable, order=1)
        right_d = DerivativeNode(expr=node.expr.right, variable=node.variable, order=1)
        new_node = BinaryOpNode(op=node.expr.op, left=left_d, right=right_d)
        return (
            new_node,
            {
                "op": node.expr.op,
                "u": to_latex(node.expr.left),
                "v": to_latex(node.expr.right),
            },
        )
    if (
        isinstance(node, DerivativeNode)
        and not node.partial
        and node.order == 1
        and isinstance(node.expr, UnaryOpNode)
        and node.expr.op == "-"
    ):
        neg_node = UnaryOpNode(
            op="-",
            operand=DerivativeNode(expr=node.expr.operand, variable=node.variable, order=1),
        )
        return (neg_node, {"op": "-", "u": "0", "v": to_latex(node.expr.operand)})
    return None


class DerivativeSumRule(BaseRule):
    """Apply d/dx(u +/- v) = d/dx(u) +/- d/dx(v)."""

    rule_id = "calculus.derivative.sum_rule"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "transform"
    priority = 112
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_sum) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_sum)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.sum_rule",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _match_const_mul(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if (
        isinstance(node, DerivativeNode)
        and not node.partial
        and node.order == 1
        and isinstance(node.expr, BinaryOpNode)
        and node.expr.op == "*"
    ):
        var = node.variable
        if _is_const_wrt(node.expr.left, var) and not _is_const_wrt(node.expr.right, var):
            new_node = BinaryOpNode(
                "*",
                node.expr.left,
                DerivativeNode(expr=node.expr.right, variable=var, order=1),
            )
            return (new_node, {"c": to_latex(node.expr.left), "f": to_latex(node.expr.right)})
        if _is_const_wrt(node.expr.right, var) and not _is_const_wrt(node.expr.left, var):
            new_node = BinaryOpNode(
                "*",
                node.expr.right,
                DerivativeNode(expr=node.expr.left, variable=var, order=1),
            )
            return (new_node, {"c": to_latex(node.expr.right), "f": to_latex(node.expr.left)})
    return None


class DerivativeConstantMultipleRule(BaseRule):
    """Pull constant factors outside differentiation: d/dx(c * f) = c * d/dx(f)."""

    rule_id = "calculus.derivative.constant_multiple"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "transform"
    priority = 111
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_const_mul) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_const_mul)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.constant_multiple",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
