"""Weierstrass universal trigonometric substitution: t = tan(x/2)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import ExprNode, IntegralNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
    replace_first_matching,
)
from math_engine.rules.calculus_1d.integrals.table import is_elementary_expr, wrap_bounds
from math_engine.verifier.integral_verifier import verify_integral_step
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _match_weierstrass(
    node: IntegralNode, ctx: RuleContext
) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
    f_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
    if f_sp is None:
        return None
    var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
    f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == node.variable})
    if not (f_sp.has(sp.sin) or f_sp.has(sp.cos)):
        return None
    _, den = sp.fraction(f_sp)
    if not (den.has(sp.sin) or den.has(sp.cos)):
        return None

    t = sp.Symbol("t", real=True)
    sin_sub = 2 * t / (1 + t**2)
    cos_sub = (1 - t**2) / (1 + t**2)
    dx_sub = 2 / (1 + t**2)
    integrand_t = sp.simplify(f_sp.subs({sp.sin(var): sin_sub, sp.cos(var): cos_sub}) * dx_sub)
    if var in integrand_t.free_symbols:
        return None
    if not integrand_t.is_rational_function(t):
        return None
    anti_t = sp.integrate(integrand_t, t)
    if not is_elementary_expr(anti_t):
        return None
    anti_x = sp.simplify(anti_t.subs(t, sp.tan(var / 2)))
    anti_ast = sympy_to_ast(anti_x)
    if anti_ast is None:
        return None

    substeps = [
        SubstepDraft(
            rule_id="calculus.integral.weierstrass_choose",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.weierstrass_choose",
            explanation_params={"var": var.name},
            before_latex=f"t = \\tan\\left(\\frac{{{var.name}}}{{2}}\\right)",
            after_latex=f"d{var.name} = \\frac{{2}}{{1 + t^{{2}}}}\\,dt",
            equation_line_latex=(
                f"t = \\tan\\left(\\frac{{{var.name}}}{{2}}\\right),\\; "
                f"\\sin {var.name} = \\frac{{2t}}{{1+t^2}},\\; "
                f"\\cos {var.name} = \\frac{{1-t^2}}{{1+t^2}},\\; "
                f"d{var.name} = \\frac{{2}}{{1+t^2}}\\,dt"
            ),
            verification=passed_symbolic(),
        ),
        SubstepDraft(
            rule_id="calculus.integral.weierstrass_rewrite",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.weierstrass_rewrite",
            explanation_params={"expr": format_sympy_latex(integrand_t)},
            before_latex=to_latex(node),
            after_latex=f"\\int {format_sympy_latex(integrand_t)}\\,dt",
            equation_line_latex=f"{to_latex(node)} = \\int {format_sympy_latex(integrand_t)}\\,dt",
            verification=passed_symbolic(),
        ),
        SubstepDraft(
            rule_id="calculus.integral.weierstrass_backsub",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.weierstrass_backsub",
            explanation_params={"var": var.name},
            before_latex=format_sympy_latex(anti_t),
            after_latex=format_sympy_latex(anti_x),
            equation_line_latex=f"{format_sympy_latex(anti_t)} = {format_sympy_latex(anti_x)}",
            verification=passed_symbolic(),
        ),
    ]
    return (wrap_bounds(anti_ast, node), substeps, {"var": var.name})


class WeierstrassSubstitutionRule(BaseRule):
    """Apply universal half-angle substitution t = tan(x/2) for rational trig integrands."""

    rule_id = "calculus.integral.weierstrass"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "transform"
    priority = 116
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(
            node: ExprNode,
        ) -> tuple[ExprNode, tuple[list[SubstepDraft], dict[str, str]]] | None:
            if not isinstance(node, IntegralNode):
                return None
            found = _match_weierstrass(node, ctx)
            if found is None:
                return None
            return (found[0], (found[1], found[2]))

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True)
        assert hit is not None
        new_node, (substeps, params) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.weierstrass",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)
