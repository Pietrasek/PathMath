"""Linearity integration rules: sum/difference splitting and constant multiple pull-out."""

from __future__ import annotations

from math_engine.ast.hashing import collect_symbols
from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ExprNode,
    FracNode,
    IntegralNode,
    NumberNode,
    UnaryOpNode,
)
from math_engine.rules.algebra._helpers import is_one
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    replace_first_matching,
)
from math_engine.verifier.integral_verifier import verify_integral_step
from shared_schemas import VerificationResult


def _match_integral_sum(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if not isinstance(node, IntegralNode):
        return None
    ig = node.integrand
    if isinstance(ig, BinaryOpNode) and ig.op in ("+", "-"):
        left_i = IntegralNode(ig.left, node.variable, node.lower, node.upper)
        right_i = IntegralNode(ig.right, node.variable, node.lower, node.upper)
        new_node = BinaryOpNode(ig.op, left_i, right_i)
        return (new_node, {"op": ig.op, "u": to_latex(ig.left), "v": to_latex(ig.right)})
    if isinstance(ig, UnaryOpNode) and ig.op == "-":
        neg_node = UnaryOpNode("-", IntegralNode(ig.operand, node.variable, node.lower, node.upper))
        return (neg_node, {"op": "-", "u": "0", "v": to_latex(ig.operand)})
    return None


class IntegralSumRule(BaseRule):
    """Apply linearity of integration: int (u +/- v) dx = int u dx +/- int v dx."""

    rule_id = "calculus.integral.sum_rule"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "transform"
    priority = 125
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_integral_sum, descend_into_limit=True) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_integral_sum, descend_into_limit=True)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.sum_rule",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)


def _match_pull_constant(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if not isinstance(node, IntegralNode):
        return None
    var = node.variable
    ig = node.integrand
    if isinstance(ig, BinaryOpNode) and ig.op == "*":
        l_has = var in collect_symbols(ig.left)
        r_has = var in collect_symbols(ig.right)
        if is_one(ig.left) and r_has:
            return (IntegralNode(ig.right, var, node.lower, node.upper), {"constant": "1"})
        if is_one(ig.right) and l_has:
            return (IntegralNode(ig.left, var, node.lower, node.upper), {"constant": "1"})
        if not l_has and r_has and not is_one(ig.left):
            new_node = BinaryOpNode(
                "*", ig.left, IntegralNode(ig.right, var, node.lower, node.upper)
            )
            return (new_node, {"constant": to_latex(ig.left)})
        if l_has and not r_has and not is_one(ig.right):
            new_node = BinaryOpNode(
                "*", ig.right, IntegralNode(ig.left, var, node.lower, node.upper)
            )
            return (new_node, {"constant": to_latex(ig.right)})
    if isinstance(ig, FracNode):
        n_has = var in collect_symbols(ig.numerator)
        d_has = var in collect_symbols(ig.denominator)
        if not n_has and d_has and not is_one(ig.numerator):
            inner_frac = FracNode(NumberNode("1"), ig.denominator)
            new_node = BinaryOpNode(
                "*", ig.numerator, IntegralNode(inner_frac, var, node.lower, node.upper)
            )
            return (new_node, {"constant": to_latex(ig.numerator)})
        if n_has and not d_has and not is_one(ig.denominator):
            coeff = FracNode(NumberNode("1"), ig.denominator)
            new_node = BinaryOpNode(
                "*", coeff, IntegralNode(ig.numerator, var, node.lower, node.upper)
            )
            return (new_node, {"constant": to_latex(coeff)})
        if (
            n_has
            and d_has
            and isinstance(ig.numerator, BinaryOpNode)
            and ig.numerator.op == "*"
            and var not in collect_symbols(ig.numerator.left)
            and not is_one(ig.numerator.left)
        ):
            inner = FracNode(ig.numerator.right, ig.denominator)
            new_node = BinaryOpNode(
                "*", ig.numerator.left, IntegralNode(inner, var, node.lower, node.upper)
            )
            return (new_node, {"constant": to_latex(ig.numerator.left)})
    return None


class IntegralConstantMultipleRule(BaseRule):
    """Factor a constant outside the integral sign."""

    rule_id = "calculus.integral.pull_constant"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "transform"
    priority = 124
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_pull_constant, descend_into_limit=True) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_pull_constant, descend_into_limit=True)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.pull_constant",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)
