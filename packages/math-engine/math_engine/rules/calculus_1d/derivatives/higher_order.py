"""Higher-order derivative decomposition: d^n/dx^n f = d^{n-1}/dx^{n-1} (d/dx f)."""

from __future__ import annotations

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import DerivativeNode, ExprNode
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    replace_first_matching,
)
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import VerificationResult


def _match_higher_order(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if isinstance(node, DerivativeNode) and not node.partial and node.order >= 2:
        inner_d = DerivativeNode(expr=node.expr, variable=node.variable, order=1, partial=False)
        outer_d = DerivativeNode(
            expr=inner_d, variable=node.variable, order=node.order - 1, partial=False
        )
        return (
            outer_d,
            {"order": str(node.order), "var": node.variable, "expr": to_latex(node.expr)},
        )
    return None


class HigherOrderDerivativeRule(BaseRule):
    """Peel one derivative order at a time so each successive derivative is shown explicitly."""

    rule_id = "calculus.derivative.higher_order_decompose"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "transform"
    priority = 115
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_higher_order) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_higher_order)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.higher_order_decompose",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
