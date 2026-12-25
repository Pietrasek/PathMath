"""Logarithmic differentiation rule for variable-base/variable-exponent powers f(x)^g(x)."""

from __future__ import annotations

from math_engine.ast.hashing import collect_symbols
from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import BinaryOpNode, DerivativeNode, ExprNode, FuncCallNode
from math_engine.rules.algebra._helpers import passed_symbolic
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
    replace_first_matching,
)
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import VerificationResult


def _match_log_diff(
    node: ExprNode,
) -> tuple[ExprNode, tuple[list[SubstepDraft], dict[str, str], str]] | None:
    if (
        isinstance(node, DerivativeNode)
        and not node.partial
        and node.order == 1
        and isinstance(node.expr, BinaryOpNode)
        and node.expr.op == "^"
    ):
        var = node.variable
        f_node, g_node = node.expr.left, node.expr.right
        if var in collect_symbols(f_node) and var in collect_symbols(g_node):
            ln_f = FuncCallNode("ln", (f_node,))
            prod = BinaryOpNode("*", g_node, ln_f)
            d_prod = DerivativeNode(expr=prod, variable=var, order=1)
            res = BinaryOpNode("*", node.expr, d_prod)
            dom = f"{to_latex(f_node)} > 0"
            substeps = [
                SubstepDraft(
                    rule_id="calculus.derivative.log_diff_take_ln",
                    rule_category="differentiation",
                    granularity_min="detailed",
                    explanation_key="rules.calculus.derivative.log_diff_take_ln",
                    explanation_params={"f": to_latex(f_node), "g": to_latex(g_node)},
                    before_latex=f"y = {to_latex(node.expr)}",
                    after_latex=f"\\ln(y) = {to_latex(prod)}",
                    equation_line_latex=(
                        f"y = {to_latex(node.expr)} \\implies \\ln(y) = {to_latex(prod)}"
                    ),
                    verification=passed_symbolic(),
                    domain_conditions_added=(dom,),
                ),
                SubstepDraft(
                    rule_id="calculus.derivative.log_diff_isolate",
                    rule_category="differentiation",
                    granularity_min="detailed",
                    explanation_key="rules.calculus.derivative.log_diff_isolate",
                    explanation_params={"var": var},
                    before_latex=f"\\frac{{y'}}{{y}} = {to_latex(d_prod)}",
                    after_latex=f"y' = {to_latex(res)}",
                    equation_line_latex=f"y' = y \\cdot {to_latex(d_prod)} = {to_latex(res)}",
                    verification=passed_symbolic(),
                ),
            ]
            return (res, (substeps, {"f": to_latex(f_node), "g": to_latex(g_node)}, dom))
    return None


class LogarithmicDerivativeRule(BaseRule):
    """Differentiate f(x)^g(x) via logarithmic differentiation with explicit substeps."""

    rule_id = "calculus.derivative.logarithmic_diff"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "transform"
    priority = 106
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_log_diff) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_log_diff)
        assert hit is not None
        new_node, (substeps, params, dom) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.logarithmic_diff",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=tuple(substeps),
            domain_conditions_added=(dom,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
