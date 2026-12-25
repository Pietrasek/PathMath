"""Indeterminate form helpers and algebraic limit rules (0/0 factor, conjugate, oo/oo)."""

from __future__ import annotations

from typing import Any, Literal

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import BinaryOpNode, ExprNode, FracNode, LimitNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import VerificationResult


def _has_sqrt(expr: Any) -> bool:
    return any(isinstance(p, sp.Pow) and p.exp == sp.Rational(1, 2) for p in expr.atoms(sp.Pow))


def classify_indeterminate(node: LimitNode, ctx: RuleContext) -> str | None:
    """Return '0/0', 'oo/oo', 'oo-oo', '1^oo', '0*oo', or None."""
    expr_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
    target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
    if expr_sp is None or target_sp is None:
        return None
    var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
    dir_str = "+-" if node.direction == "both" else node.direction
    num, den = sp.fraction(expr_sp)
    if den != 1:
        n_lim = sp.limit(num, var, target_sp, dir=dir_str)
        d_lim = sp.limit(den, var, target_sp, dir=dir_str)
        if n_lim == 0 and d_lim == 0:
            return "0/0"
        if n_lim in (sp.oo, -sp.oo, sp.zoo) and d_lim in (sp.oo, -sp.oo, sp.zoo):
            return "oo/oo"
    if isinstance(expr_sp, sp.Add) and len(expr_sp.args) == 2:
        l1 = sp.limit(expr_sp.args[0], var, target_sp, dir=dir_str)
        l2 = sp.limit(expr_sp.args[1], var, target_sp, dir=dir_str)
        if (l1 == sp.oo and l2 == -sp.oo) or (l1 == -sp.oo and l2 == sp.oo):
            return "oo-oo"
    if isinstance(expr_sp, sp.Pow):
        b_lim = sp.limit(expr_sp.base, var, target_sp, dir=dir_str)
        e_lim = sp.limit(expr_sp.exp, var, target_sp, dir=dir_str)
        if b_lim == 1 and e_lim in (sp.oo, -sp.oo):
            return "1^oo"
    return None


class FactorCancelLimitRule(BaseRule):
    """Resolve 0/0 rational limits by factoring numerator/denominator and cancelling (x - a)."""

    rule_id = "calculus.limit.factor_cancel_0_over_0"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "transform"
    priority = 102
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str], str] | None:
        if ctx.operation in ("limit_lhopital", "limit_taylor"):
            return None
        if not (isinstance(node, LimitNode) and isinstance(node.expr, FracNode)):
            return None
        if classify_indeterminate(node, ctx) != "0/0":
            return None
        num_sp = ast_to_sympy(node.expr.numerator, ctx.assumptions, ctx.conventions)
        den_sp = ast_to_sympy(node.expr.denominator, ctx.assumptions, ctx.conventions)
        target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
        if num_sp is None or den_sp is None or target_sp is None:
            return None
        if _has_sqrt(num_sp) or _has_sqrt(den_sp):
            return None
        var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
        if not (num_sp.is_polynomial(var) and den_sp.is_polynomial(var)):
            return None
        common = sp.gcd(num_sp, den_sp)
        if common == 1 or common.is_number:
            return None
        num_fac = sp.factor(num_sp)
        den_fac = sp.factor(den_sp)
        cancelled = sp.cancel(num_sp / den_sp)
        cancelled_ast = sympy_to_ast(cancelled)
        if cancelled_ast is None:
            return None
        new_lim = LimitNode(
            expr=cancelled_ast,
            variable=node.variable,
            target=node.target,
            direction=node.direction,
        )
        factor_lx = format_sympy_latex(common)
        dom = f"{node.variable} \\neq {to_latex(node.target)}"
        substeps = [
            SubstepDraft(
                rule_id="calculus.limit.indeterminate_check",
                rule_category="limits",
                granularity_min="detailed",
                explanation_key="rules.calculus.limit.indeterminate_check",
                explanation_params={"form": "0/0"},
                before_latex=to_latex(node),
                after_latex="\\left[\\frac{0}{0}\\right]",
                equation_line_latex=f"{to_latex(node)} = \\left[\\frac{{0}}{{0}}\\right]",
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="algebra.fraction.factor_num_den",
                rule_category="factorization",
                granularity_min="detailed",
                explanation_key="rules.algebra.fraction.factor_num_den",
                explanation_params={"factor": factor_lx},
                before_latex=to_latex(node.expr),
                after_latex=f"\\frac{{{format_sympy_latex(num_fac)}}}{{{format_sympy_latex(den_fac)}}}",
                equation_line_latex=(
                    f"{to_latex(node.expr)} = "
                    f"\\frac{{{format_sympy_latex(num_fac)}}}{{{format_sympy_latex(den_fac)}}} = "
                    f"{format_sympy_latex(cancelled)}"
                ),
                verification=passed_symbolic(),
                domain_conditions_added=(dom,),
            ),
        ]
        return (new_lim, substeps, {"factor": factor_lx}, dom)

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        new_lim, substeps, params, dom = hit
        return RuleApplication(
            after=new_lim,
            explanation_key="rules.calculus.limit.factor_cancel_0_over_0",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_lim)}",
            substeps=tuple(substeps),
            domain_conditions_added=(dom,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class ConjugateLimitRule(BaseRule):
    """Resolve 0/0 or oo-oo radical limits by multiplying by the conjugate."""

    rule_id = "calculus.limit.rationalize_conjugate"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "transform"
    priority = 101
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
        if not isinstance(node, LimitNode):
            return None
        form = classify_indeterminate(node, ctx)
        if form not in ("0/0", "oo-oo"):
            return None

        # Case 1: 0/0 with radical binomial in numerator
        if form == "0/0" and isinstance(node.expr, FracNode):
            num = node.expr.numerator
            if isinstance(num, BinaryOpNode) and num.op in ("+", "-"):
                if "sqrt" not in to_latex(num):
                    return None
                conj_op: Literal["+", "-"] = "-" if num.op == "+" else "+"
                conj_ast = BinaryOpNode(conj_op, num.left, num.right)
                conj_sp = ast_to_sympy(conj_ast, ctx.assumptions, ctx.conventions)
                num_sp = ast_to_sympy(num, ctx.assumptions, ctx.conventions)
                den_sp = ast_to_sympy(node.expr.denominator, ctx.assumptions, ctx.conventions)
                if conj_sp is None or num_sp is None or den_sp is None:
                    return None
                prod_num = sp.simplify(sp.expand(num_sp * conj_sp))
                simplified_expr = sp.cancel(prod_num / (den_sp * conj_sp))
                after_ast = sympy_to_ast(simplified_expr)
                if after_ast is None:
                    return None
                new_lim = LimitNode(
                    expr=after_ast,
                    variable=node.variable,
                    target=node.target,
                    direction=node.direction,
                )
                substeps = [
                    SubstepDraft(
                        rule_id="calculus.limit.indeterminate_check",
                        rule_category="limits",
                        granularity_min="detailed",
                        explanation_key="rules.calculus.limit.indeterminate_check",
                        explanation_params={"form": "0/0"},
                        before_latex=to_latex(node),
                        after_latex="\\left[\\frac{0}{0}\\right]",
                        equation_line_latex=f"{to_latex(node)} = \\left[\\frac{{0}}{{0}}\\right]",
                        verification=passed_symbolic(),
                    ),
                    SubstepDraft(
                        rule_id="algebra.radical.multiply_conjugate",
                        rule_category="radicals",
                        granularity_min="detailed",
                        explanation_key="rules.algebra.radical.multiply_conjugate",
                        explanation_params={"conjugate": to_latex(conj_ast)},
                        before_latex=to_latex(node.expr),
                        after_latex=to_latex(after_ast),
                        equation_line_latex=(
                            f"\\frac{{{format_sympy_latex(prod_num)}}}"
                            f"{{({to_latex(node.expr.denominator)})({to_latex(conj_ast)})}} = "
                            f"{to_latex(after_ast)}"
                        ),
                        verification=passed_symbolic(),
                    ),
                ]
                return (new_lim, substeps, {"conjugate": to_latex(conj_ast)})

        # Case 2: oo - oo with radical difference A - B
        if form == "oo-oo" and isinstance(node.expr, BinaryOpNode) and node.expr.op == "-":
            if "sqrt" not in to_latex(node.expr):
                return None
            conj_ast = BinaryOpNode("+", node.expr.left, node.expr.right)
            conj_sp = ast_to_sympy(conj_ast, ctx.assumptions, ctx.conventions)
            expr_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
            if conj_sp is None or expr_sp is None:
                return None
            num_sp = sp.simplify(sp.expand(expr_sp * conj_sp))
            frac_sp = num_sp / conj_sp
            after_ast = sympy_to_ast(frac_sp)
            if after_ast is None:
                return None
            new_lim = LimitNode(
                expr=after_ast,
                variable=node.variable,
                target=node.target,
                direction=node.direction,
            )
            substeps = [
                SubstepDraft(
                    rule_id="calculus.limit.indeterminate_check",
                    rule_category="limits",
                    granularity_min="detailed",
                    explanation_key="rules.calculus.limit.indeterminate_check",
                    explanation_params={"form": "\\infty - \\infty"},
                    before_latex=to_latex(node),
                    after_latex="[\\infty - \\infty]",
                    equation_line_latex=f"{to_latex(node)} = [\\infty - \\infty]",
                    verification=passed_symbolic(),
                ),
                SubstepDraft(
                    rule_id="algebra.radical.multiply_conjugate",
                    rule_category="radicals",
                    granularity_min="detailed",
                    explanation_key="rules.algebra.radical.multiply_conjugate",
                    explanation_params={"conjugate": to_latex(conj_ast)},
                    before_latex=to_latex(node.expr),
                    after_latex=to_latex(after_ast),
                    equation_line_latex=(
                        f"\\frac{{({to_latex(node.expr)})({to_latex(conj_ast)})}}"
                        f"{{{to_latex(conj_ast)}}} = {to_latex(after_ast)}"
                    ),
                    verification=passed_symbolic(),
                ),
            ]
            return (new_lim, substeps, {"conjugate": to_latex(conj_ast)})

        return None

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        new_lim, substeps, params = hit
        return RuleApplication(
            after=new_lim,
            explanation_key="rules.calculus.limit.rationalize_conjugate",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_lim)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class HighestPowerLimitRule(BaseRule):
    """Resolve oo/oo rational limits at infinity by dividing through by highest power of x."""

    rule_id = "calculus.limit.divide_highest_power"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "evaluate"
    priority = 100
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
        if not (isinstance(node, LimitNode) and isinstance(node.expr, FracNode)):
            return None
        target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
        if target_sp not in (sp.oo, -sp.oo):
            return None
        if classify_indeterminate(node, ctx) != "oo/oo":
            return None
        num_sp = ast_to_sympy(node.expr.numerator, ctx.assumptions, ctx.conventions)
        den_sp = ast_to_sympy(node.expr.denominator, ctx.assumptions, ctx.conventions)
        if num_sp is None or den_sp is None:
            return None
        var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
        if num_sp.is_polynomial(var) and den_sp.is_polynomial(var):
            deg_n = sp.Poly(num_sp, var).degree()
            deg_d = sp.Poly(den_sp, var).degree()
            max_deg = max(deg_n, deg_d)
            if max_deg <= 0:
                return None
            divisor = var**max_deg
            num_div = sp.expand(num_sp / divisor)
            den_div = sp.expand(den_sp / divisor)
        elif _has_sqrt(num_sp) or _has_sqrt(den_sp):
            max_deg = 0
            for k in (1, 2, 3, 4):
                n_lim = sp.limit(num_sp / var**k, var, target_sp)
                d_lim = sp.limit(den_sp / var**k, var, target_sp)
                n_fin_nz = n_lim not in (0, sp.oo, -sp.oo, sp.zoo, sp.nan)
                d_fin_nz = d_lim not in (0, sp.oo, -sp.oo, sp.zoo, sp.nan)
                if n_fin_nz or d_fin_nz:
                    max_deg = k
                    break
            if max_deg <= 0:
                return None
            divisor = var**max_deg
            signed_var = (
                sp.Symbol(node.variable, positive=True)
                if target_sp == sp.oo
                else (sp.Symbol(node.variable, negative=True))
            )
            num_div = sp.simplify(num_sp.subs(var, signed_var) / (signed_var**max_deg))
            den_div = sp.simplify(den_sp.subs(var, signed_var) / (signed_var**max_deg))
        else:
            return None
        lim_val = sp.limit(num_sp / den_sp, var, target_sp)
        after_ast = sympy_to_ast(lim_val)
        if after_ast is None:
            return None
        substeps = [
            SubstepDraft(
                rule_id="calculus.limit.indeterminate_check",
                rule_category="limits",
                granularity_min="detailed",
                explanation_key="rules.calculus.limit.indeterminate_check",
                explanation_params={"form": "\\infty/\\infty"},
                before_latex=to_latex(node),
                after_latex="\\left[\\frac{\\infty}{\\infty}\\right]",
                equation_line_latex=(
                    f"{to_latex(node)} = \\left[\\frac{{\\infty}}{{\\infty}}\\right]"
                ),
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="calculus.limit.divide_terms_by_power",
                rule_category="limits",
                granularity_min="detailed",
                explanation_key="rules.calculus.limit.divide_terms_by_power",
                explanation_params={"power": format_sympy_latex(divisor)},
                before_latex=to_latex(node.expr),
                after_latex=f"\\frac{{{format_sympy_latex(num_div)}}}{{{format_sympy_latex(den_div)}}}",
                equation_line_latex=(
                    f"\\frac{{{format_sympy_latex(num_div)}}}{{{format_sympy_latex(den_div)}}} "
                    f"\\xrightarrow{{{node.variable} \\to {to_latex(node.target)}}} "
                    f"{format_sympy_latex(lim_val)}"
                ),
                verification=passed_symbolic(),
            ),
        ]
        return (
            after_ast,
            substeps,
            {"power": format_sympy_latex(divisor), "result": format_sympy_latex(lim_val)},
        )

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        after_ast, substeps, params = hit
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.calculus.limit.divide_highest_power",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(after_ast)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
