"""Partial fractions decomposition rule for rational 1D integrals."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import BinaryOpNode, ExprNode, IntegralNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
    replace_first_matching,
)
from math_engine.verifier.integral_verifier import verify_integral_step
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _match_partial_fractions(
    node: IntegralNode, ctx: RuleContext
) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
    f_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
    if f_sp is None:
        return None
    var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
    f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == node.variable})
    num, den = sp.fraction(f_sp)
    if den == 1 or not num.is_polynomial(var) or not den.is_polynomial(var):
        return None
    deg_d = sp.Poly(den, var).degree()
    deg_n = sp.Poly(num, var).degree()
    if deg_d < 2:
        return None
    # Skip pure power 1/x^k and irreducible 1/(x^2 + a^2)
    if isinstance(den, sp.Pow) and den.base == var:
        return None
    if deg_d == 2 and deg_n == 0:
        _c, factors = sp.factor_list(den)
        if len(factors) == 1 and factors[0][1] == 1:
            return None

    decomposed = sp.apart(f_sp, var)
    if decomposed == f_sp or not isinstance(decomposed, sp.Add):
        # Also split (A*x + B) / (x^2 + c) -> A*x/(x^2+c) + B/(x^2+c)
        if deg_d == 2 and deg_n == 1:
            n_poly = sp.Poly(num, var)
            a_coeff, b_coeff = n_poly.all_coeffs()
            if a_coeff != 0 and b_coeff != 0:
                t1 = sympy_to_ast(a_coeff * var / den)
                t2 = sympy_to_ast(b_coeff / den)
                if t1 is not None and t2 is not None:
                    sum_ast = BinaryOpNode("+", t1, t2)
                    new_int = IntegralNode(sum_ast, node.variable, node.lower, node.upper)
                    sub = SubstepDraft(
                        rule_id="calculus.integral.pf_decompose",
                        rule_category="integration",
                        granularity_min="detailed",
                        explanation_key="rules.calculus.integral.pf_decompose",
                        explanation_params={
                            "before": format_sympy_latex(f_sp),
                            "after": to_latex(sum_ast),
                        },
                        before_latex=format_sympy_latex(f_sp),
                        after_latex=to_latex(sum_ast),
                        equation_line_latex=f"{format_sympy_latex(f_sp)} = {to_latex(sum_ast)}",
                        verification=passed_symbolic(),
                    )
                    return (new_int, [sub], {"denominator": format_sympy_latex(den)})
        return None

    dec_ast = sympy_to_ast(decomposed)
    if dec_ast is None:
        return None
    den_fac = sp.factor(den)
    new_int = IntegralNode(dec_ast, node.variable, node.lower, node.upper)
    substeps = [
        SubstepDraft(
            rule_id="calculus.integral.pf_factor_den",
            rule_category="factorization",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.pf_factor_den",
            explanation_params={
                "den": format_sympy_latex(den),
                "factored": format_sympy_latex(den_fac),
            },
            before_latex=format_sympy_latex(den),
            after_latex=format_sympy_latex(den_fac),
            equation_line_latex=f"{format_sympy_latex(den)} = {format_sympy_latex(den_fac)}",
            verification=passed_symbolic(),
        ),
        SubstepDraft(
            rule_id="calculus.integral.pf_decompose",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.pf_decompose",
            explanation_params={
                "before": format_sympy_latex(f_sp),
                "after": format_sympy_latex(decomposed),
            },
            before_latex=format_sympy_latex(f_sp),
            after_latex=format_sympy_latex(decomposed),
            equation_line_latex=f"{format_sympy_latex(f_sp)} = {format_sympy_latex(decomposed)}",
            verification=passed_symbolic(),
        ),
    ]
    return (new_int, substeps, {"denominator": format_sympy_latex(den_fac)})


class PartialFractionsRule(BaseRule):
    """Decompose rational integrand into partial fractions step by step."""

    rule_id = "calculus.integral.partial_fractions"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "transform"
    priority = 118
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(
            node: ExprNode,
        ) -> tuple[ExprNode, tuple[list[SubstepDraft], dict[str, str]]] | None:
            if not isinstance(node, IntegralNode):
                return None
            found = _match_partial_fractions(node, ctx)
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
            explanation_key="rules.calculus.integral.partial_fractions",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)
