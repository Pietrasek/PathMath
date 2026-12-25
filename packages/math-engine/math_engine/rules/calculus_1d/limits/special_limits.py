"""Special limits: trigonometric, Euler (1+a/x)^(bx), and exponential/logarithmic (1A)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import ExprNode, FracNode, LimitNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import VerificationResult


class SpecialTrigLimitRule(BaseRule):
    """Evaluate lim_{x->0} sin(kx)/(mx), tan(kx)/(mx), and (1-cos(kx))/x^2."""

    rule_id = "calculus.limit.special_trig"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "evaluate"
    priority = 104
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
        if not (isinstance(node, LimitNode) and isinstance(node.expr, FracNode)):
            return None
        target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
        if target_sp != 0:
            return None
        expr_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
        if expr_sp is None or not expr_sp.has(sp.sin, sp.tan, sp.cos):
            return None
        num_sp = ast_to_sympy(node.expr.numerator, ctx.assumptions, ctx.conventions)
        den_sp = ast_to_sympy(node.expr.denominator, ctx.assumptions, ctx.conventions)
        var = sp.Symbol(node.variable)
        if num_sp is None or den_sp is None:
            return None

        # sin(k*x) / (m*x) or tan(k*x) / (m*x)
        if isinstance(num_sp, (sp.sin, sp.tan)) and den_sp.is_polynomial(var):
            k = sp.simplify(num_sp.args[0] / var)
            m = sp.simplify(den_sp / var)
            if var not in k.free_symbols and var not in m.free_symbols and m != 0:
                res_sp = sp.simplify(k / m)
                after_ast = sympy_to_ast(res_sp)
                if after_ast is None:
                    return None
                fn_name = "sin" if isinstance(num_sp, sp.sin) else "tan"
                sub = SubstepDraft(
                    rule_id="calculus.limit.special_trig_match",
                    rule_category="limits",
                    granularity_min="detailed",
                    explanation_key="rules.calculus.limit.special_trig_match",
                    explanation_params={
                        "fn": fn_name,
                        "k": format_sympy_latex(k),
                        "m": format_sympy_latex(m),
                    },
                    before_latex=to_latex(node),
                    after_latex=format_sympy_latex(res_sp),
                    equation_line_latex=(
                        f"\\lim_{{{var.name} \\to 0}} "
                        f"\\frac{{\\{fn_name}({format_sympy_latex(k)}{var.name})}}"
                        f"{{{format_sympy_latex(k)}{var.name}}} \\cdot "
                        f"\\frac{{{format_sympy_latex(k)}}}{{{format_sympy_latex(m)}}} = "
                        f"1 \\cdot {format_sympy_latex(res_sp)} = {format_sympy_latex(res_sp)}"
                    ),
                    verification=passed_symbolic(),
                )
                return (after_ast, [sub], {"fn": fn_name, "result": format_sympy_latex(res_sp)})

        # (1 - cos(k*x)) / x^2
        if num_sp.has(sp.cos) and sp.simplify(den_sp / (var**2)).is_number:
            m = sp.simplify(den_sp / (var**2))
            cos_term = next((t for t in sp.Add.make_args(num_sp) if t.has(sp.cos)), None)
            if cos_term is not None and sp.simplify(num_sp - (1 - cos_term.args[-1])) == 0:
                k = sp.simplify(cos_term.args[-1].args[0] / var)
                if var not in k.free_symbols and m != 0:
                    res_sp = sp.simplify(k**2 / (2 * m))
                    after_ast = sympy_to_ast(res_sp)
                    if after_ast is not None:
                        return (after_ast, [], {"fn": "cos", "result": format_sympy_latex(res_sp)})
        return None

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        after_ast, substeps, params = hit
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.calculus.limit.special_trig",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(after_ast)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class SpecialEulerLimitRule(BaseRule):
    """Evaluate lim_{x->oo} (1 + a/x)^(b*x) = e^(a*b)."""

    rule_id = "calculus.limit.special_euler"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "evaluate"
    priority = 104
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
        if not isinstance(node, LimitNode):
            return None
        target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
        if target_sp not in (sp.oo, -sp.oo):
            return None
        expr_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
        if expr_sp is None or not isinstance(expr_sp, sp.Pow):
            return None
        var = sp.Symbol(node.variable)
        base_diff = sp.simplify(expr_sp.base - 1)
        a = sp.simplify(base_diff * var)
        b = sp.simplify(expr_sp.exp / var)
        if var in a.free_symbols or var in b.free_symbols or a == 0 or b == 0:
            return None
        exp_val = sp.simplify(a * b)
        res_sp = sp.exp(exp_val)
        after_ast = sympy_to_ast(res_sp)
        if after_ast is None:
            return None
        sub = SubstepDraft(
            rule_id="calculus.limit.indeterminate_check",
            rule_category="limits",
            granularity_min="detailed",
            explanation_key="rules.calculus.limit.indeterminate_check",
            explanation_params={"form": "1^{\\infty}"},
            before_latex=to_latex(node),
            after_latex="\\left[1^{\\infty}\\right]",
            equation_line_latex=(
                f"{to_latex(node)} = \\left[1^{{\\infty}}\\right] = "
                f"e^{{{format_sympy_latex(a)} \\cdot {format_sympy_latex(b)}}} = "
                f"{format_sympy_latex(res_sp)}"
            ),
            verification=passed_symbolic(),
        )
        return (
            after_ast,
            [sub],
            {
                "a": format_sympy_latex(a),
                "b": format_sympy_latex(b),
                "result": format_sympy_latex(res_sp),
            },
        )

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        after_ast, substeps, params = hit
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.calculus.limit.special_euler",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(after_ast)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class SpecialLogExpLimitRule(BaseRule):
    """Evaluate lim_{x->0} (e^{kx}-1)/x = k and lim_{x->0} log_b(1+kx)/x = k/ln(b) (Decision 1A)."""

    rule_id = "calculus.limit.special_log_exp"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "evaluate"
    priority = 104
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
        if not (isinstance(node, LimitNode) and isinstance(node.expr, FracNode)):
            return None
        target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
        if target_sp != 0:
            return None
        num_sp = ast_to_sympy(node.expr.numerator, ctx.assumptions, ctx.conventions)
        den_sp = ast_to_sympy(node.expr.denominator, ctx.assumptions, ctx.conventions)
        var = sp.Symbol(node.variable)
        if num_sp is None or den_sp is None or not sp.simplify(den_sp / var).is_number:
            return None
        m = sp.simplify(den_sp / var)
        if m == 0:
            return None

        # (e^{k*x} - 1) / (m*x)
        if num_sp.has(sp.E, sp.exp):
            candidate = sp.simplify(num_sp + 1)
            if isinstance(candidate, sp.exp) or (
                isinstance(candidate, sp.Pow) and candidate.base == sp.E
            ):
                exponent = candidate.args[0] if isinstance(candidate, sp.exp) else candidate.exp
                k = sp.simplify(exponent / var)
                if var not in k.free_symbols:
                    res_sp = sp.simplify(k / m)
                    after_ast = sympy_to_ast(res_sp)
                    if after_ast is not None:
                        return (after_ast, [], {"result": format_sympy_latex(res_sp)})

        # ln(1 + k*x) / (m*x) or log_10(1 + k*x) / (m*x) (honoring log_base)
        if num_sp.has(sp.log):
            lim_sp = sp.simplify(sp.limit(num_sp / den_sp, var, 0))
            if lim_sp not in (sp.oo, -sp.oo, sp.zoo, sp.nan):
                # Only trigger for single log(1 + k*x) pattern
                raw_num = node.expr.numerator
                if raw_num.__class__.__name__ == "FuncCallNode" and getattr(
                    raw_num, "name", ""
                ) in ("ln", "log"):
                    after_ast = sympy_to_ast(lim_sp)
                    if after_ast is not None:
                        sub = SubstepDraft(
                            rule_id="calculus.limit.special_log_base",
                            rule_category="limits",
                            granularity_min="detailed",
                            explanation_key="rules.calculus.limit.special_log_base",
                            explanation_params={
                                "base": "10"
                                if (
                                    getattr(raw_num, "subscript", None) == "10"
                                    or (
                                        getattr(raw_num, "name", "") == "log"
                                        and not getattr(raw_num, "subscript", None)
                                        and ctx.conventions.log_base == "log10"
                                    )
                                )
                                else "e",
                                "result": format_sympy_latex(lim_sp),
                            },
                            before_latex=to_latex(node),
                            after_latex=format_sympy_latex(lim_sp),
                            equation_line_latex=f"{to_latex(node)} = {format_sympy_latex(lim_sp)}",
                            verification=passed_symbolic(),
                        )
                        return (after_ast, [sub], {"result": format_sympy_latex(lim_sp)})
        return None

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        after_ast, substeps, params = hit
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.calculus.limit.special_log_exp",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(after_ast)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
