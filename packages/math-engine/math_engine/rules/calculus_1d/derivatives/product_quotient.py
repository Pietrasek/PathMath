"""Product and quotient rules for 1D differentiation."""

from __future__ import annotations

from math_engine.ast.hashing import collect_symbols
from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    DerivativeNode,
    ExprNode,
    FracNode,
    NumberNode,
)
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    replace_first_matching,
)
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import VerificationResult


def _match_product(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if (
        isinstance(node, DerivativeNode)
        and not node.partial
        and node.order == 1
        and isinstance(node.expr, BinaryOpNode)
        and node.expr.op == "*"
    ):
        var = node.variable
        u, v = node.expr.left, node.expr.right
        if var in collect_symbols(u) and var in collect_symbols(v):
            res = BinaryOpNode(
                "+",
                BinaryOpNode("*", DerivativeNode(expr=u, variable=var, order=1), v),
                BinaryOpNode("*", u, DerivativeNode(expr=v, variable=var, order=1)),
            )
            return (res, {"u": to_latex(u), "v": to_latex(v)})
    return None


class DerivativeProductRule(BaseRule):
    """Apply d/dx(u * v) = u' * v + u * v' leaving derivatives explicit for next steps."""

    rule_id = "calculus.derivative.product_rule"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "transform"
    priority = 105
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_product) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_product)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.product_rule",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _match_quotient(node: ExprNode) -> tuple[ExprNode, tuple[dict[str, str], str]] | None:
    if (
        isinstance(node, DerivativeNode)
        and not node.partial
        and node.order == 1
        and isinstance(node.expr, FracNode)
    ):
        var = node.variable
        u, v = node.expr.numerator, node.expr.denominator
        if var not in collect_symbols(v):
            # Constant denominator c: pull 1/c out
            res: ExprNode = FracNode(DerivativeNode(expr=u, variable=var, order=1), v)
            return (res, ({"u": to_latex(u), "v": to_latex(v)}, f"{to_latex(v)} \\neq 0"))
        num = BinaryOpNode(
            "-",
            BinaryOpNode("*", DerivativeNode(expr=u, variable=var, order=1), v),
            BinaryOpNode("*", u, DerivativeNode(expr=v, variable=var, order=1)),
        )
        den = BinaryOpNode("^", v, NumberNode("2"))
        res = FracNode(num, den)
        return (res, ({"u": to_latex(u), "v": to_latex(v)}, f"{to_latex(v)} \\neq 0"))
    return None


class DerivativeQuotientRule(BaseRule):
    """Apply d/dx(u / v) = (u' * v - u * v') / v^2 with domain condition v != 0."""

    rule_id = "calculus.derivative.quotient_rule"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "transform"
    priority = 105
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_quotient) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_quotient)
        assert hit is not None
        new_node, (params, dom) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.quotient_rule",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            domain_conditions_added=(dom,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
