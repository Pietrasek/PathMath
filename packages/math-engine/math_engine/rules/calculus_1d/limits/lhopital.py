"""L'Hopital's rule with explicit indeterminate-form check and derivative substeps."""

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


class LHopitalRule(BaseRule):
    """Apply L'Hopital's rule to verified 0/0 or oo/oo limits with explicit f' and g' substeps."""

    rule_id = "calculus.limit.lhopital"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "transform"
    priority = 95
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
        if ctx.operation == "limit_taylor":
            return None
        if not (isinstance(node, LimitNode) and isinstance(node.expr, FracNode)):
            return None
        form = classify_indeterminate(node, ctx)
        if form not in ("0/0", "oo/oo"):
            return None
        num_sp = ast_to_sympy(node.expr.numerator, ctx.assumptions, ctx.conventions)
        den_sp = ast_to_sympy(node.expr.denominator, ctx.assumptions, ctx.conventions)
        target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
        if num_sp is None or den_sp is None or target_sp is None:
            return None
        var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
        d_num = sp.simplify(sp.diff(num_sp, var))
        d_den = sp.simplify(sp.diff(den_sp, var))
        if d_den == 0:
            return None
        d_num_ast = sympy_to_ast(d_num)
        d_den_ast = sympy_to_ast(d_den)
        if d_num_ast is None or d_den_ast is None:
            return None

        # Verify L'Hopital preserves limit value before committing.
        dir_str = "+-" if node.direction == "both" else node.direction
        lim_before = sp.limit(num_sp / den_sp, var, target_sp, dir=dir_str)
        lim_after = sp.limit(d_num / d_den, var, target_sp, dir=dir_str)
        if lim_before != lim_after and sp.simplify(lim_before - lim_after) != 0:
            return None

        new_frac = FracNode(d_num_ast, d_den_ast)
        new_lim = LimitNode(
            expr=new_frac,
            variable=node.variable,
            target=node.target,
            direction=node.direction,
        )
        form_lx = "\\frac{0}{0}" if form == "0/0" else "\\frac{\\infty}{\\infty}"
        substeps = [
            SubstepDraft(
                rule_id="calculus.limit.indeterminate_check",
                rule_category="limits",
                granularity_min="detailed",
                explanation_key="rules.calculus.limit.indeterminate_check",
                explanation_params={"form": form},
                before_latex=to_latex(node),
                after_latex=f"\\left[{form_lx}\\right]",
                equation_line_latex=f"{to_latex(node)} = \\left[{form_lx}\\right]",
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="calculus.limit.lhopital_diff_num",
                rule_category="differentiation",
                granularity_min="detailed",
                explanation_key="rules.calculus.limit.lhopital_diff_num",
                explanation_params={"var": var.name},
                before_latex=f"\\frac{{d}}{{d{var.name}}}\\left({to_latex(node.expr.numerator)}\\right)",
                after_latex=format_sympy_latex(d_num),
                equation_line_latex=(
                    f"f'({var.name}) = \\frac{{d}}{{d{var.name}}}"
                    f"\\left({to_latex(node.expr.numerator)}\\right) "
                    f"= {format_sympy_latex(d_num)}"
                ),
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="calculus.limit.lhopital_diff_den",
                rule_category="differentiation",
                granularity_min="detailed",
                explanation_key="rules.calculus.limit.lhopital_diff_den",
                explanation_params={"var": var.name},
                before_latex=(
                    f"\\frac{{d}}{{d{var.name}}}\\left({to_latex(node.expr.denominator)}\\right)"
                ),
                after_latex=format_sympy_latex(d_den),
                equation_line_latex=(
                    f"g'({var.name}) = \\frac{{d}}{{d{var.name}}}"
                    f"\\left({to_latex(node.expr.denominator)}\\right) "
                    f"= {format_sympy_latex(d_den)}"
                ),
                verification=passed_symbolic(),
            ),
        ]
        return (new_lim, substeps, {"form": form, "var": var.name})

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        new_lim, substeps, params = hit
        return RuleApplication(
            after=new_lim,
            explanation_key="rules.calculus.limit.lhopital",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} \\overset{{H}}{{=}} {to_latex(new_lim)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
