"""Local Maclaurin/Taylor expansion rule for 0/0 limits (e.g. (sin(x)-x)/x^3)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import ExprNode, FracNode, LimitNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.calculus_1d.limits.indeterminate import classify_indeterminate
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import VerificationResult


class LocalTaylorLimitRule(BaseRule):
    """Resolve 0/0 limits at x->0 by substituting local Maclaurin series with o(x^n)."""

    rule_id = "calculus.limit.local_taylor"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "evaluate"
    priority = 103
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
        if ctx.operation != "limit_taylor":
            return None
        if not (isinstance(node, LimitNode) and isinstance(node.expr, FracNode)):
            return None
        target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
        if target_sp != 0 or classify_indeterminate(node, ctx) != "0/0":
            return None
        num_sp = ast_to_sympy(node.expr.numerator, ctx.assumptions, ctx.conventions)
        den_sp = ast_to_sympy(node.expr.denominator, ctx.assumptions, ctx.conventions)
        if num_sp is None or den_sp is None:
            return None
        var = sp.Symbol(node.variable)
        order = 4
        if den_sp.is_polynomial(var):
            order = max(4, sp.Poly(den_sp, var).degree() + 1)
        num_poly = num_sp.series(var, 0, order).removeO()
        den_poly = den_sp.series(var, 0, order).removeO()
        if num_poly == 0 or den_poly == 0:
            return None
        lim_val = sp.simplify(sp.limit(num_sp / den_sp, var, 0))
        after_ast = sympy_to_ast(lim_val)
        if after_ast is None:
            return None
        substeps = [
            SubstepDraft(
                rule_id="calculus.limit.taylor_expand_terms",
                rule_category="limits",
                granularity_min="detailed",
                explanation_key="rules.calculus.limit.taylor_expand_terms",
                explanation_params={"order": str(order), "var": var.name},
                before_latex=to_latex(node.expr),
                after_latex=(
                    f"\\frac{{{format_sympy_latex(num_poly)} + o({var.name}^{{{order - 1}}})}}"
                    f"{{{format_sympy_latex(den_poly)}}}"
                ),
                equation_line_latex=(
                    f"{to_latex(node.expr)} = "
                    f"\\frac{{{format_sympy_latex(num_poly)} + o({var.name}^{{{order - 1}}})}}"
                    f"{{{format_sympy_latex(den_poly)}}}"
                ),
                verification=passed_symbolic(),
            ),
        ]
        return (after_ast, substeps, {"order": str(order), "result": format_sympy_latex(lim_val)})

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        after_ast, substeps, params = hit
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.calculus.limit.local_taylor",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(after_ast)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
