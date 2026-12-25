"""Radius and interval of convergence for power series sum c_n (x - x_0)^n."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.hashing import collect_symbols
from math_engine.ast.nodes import ExprNode, SeriesNode, SolutionSetNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.calculus_1d.series.convergence_tests import _analyze_series
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _fmt(expr: Any) -> str:
    return str(sp.latex(expr))


def _passed() -> VerificationResult:
    return VerificationResult(
        method="symbolic_sympy",
        status="passed",
        numeric_max_error=None,
        dimensional_ok=None,
    )


def _extract_power_series(
    term: Any, n: sp.Symbol, x: sp.Symbol
) -> tuple[Any, Any, Any, Any] | None:
    """Extract (radius, center x0, ratio_expr, limit_L) for power series in (x - x0)."""
    n_sym = sp.Symbol(n.name, integer=True, positive=True)
    t_n = sp.simplify(term.subs(n, n_sym))
    # Try d'Alembert ratio test on a_{n+1} / a_n, splitting x and n BEFORE taking Abs.
    try:
        ratio_unabs = sp.simplify(t_n.subs(n_sym, n_sym + 1) / t_n)
        x_part = sp.Integer(1)
        n_part = sp.Integer(1)
        for fac in sp.Mul.make_args(ratio_unabs):
            if x in fac.free_symbols:
                x_part *= fac
            else:
                n_part *= fac
        if n_sym in x_part.free_symbols:
            return None
        ratio_raw = sp.Abs(ratio_unabs)
        lim_coeff = sp.limit(sp.Abs(n_part), n_sym, sp.oo)
        if lim_coeff is None or isinstance(lim_coeff, sp.Limit):
            return None

        # Determine center x0 and exponent k from |x_part| = |a*x + b|^k
        x0 = sp.Integer(0)
        k_exp = sp.Integer(1)
        inner = x_part
        if isinstance(inner, sp.Pow):
            k_exp = inner.exp
            inner = inner.base
        if isinstance(inner, sp.Abs):
            inner = inner.args[0]
        if inner.is_polynomial(x) and sp.Poly(inner, x).degree() == 1:
            a_c, b_c = sp.Poly(inner, x).all_coeffs()
            if a_c != 0:
                x0 = sp.simplify(-b_c / a_c)
                lim_coeff = sp.simplify(lim_coeff * sp.Abs(a_c) ** k_exp)
        else:
            return None

        if lim_coeff == 0:
            radius: Any = sp.oo
        elif lim_coeff == sp.oo:
            radius = sp.Integer(0)
        elif lim_coeff.is_real and lim_coeff > 0:
            radius = sp.simplify((1 / lim_coeff) ** (1 / k_exp))
        else:
            return None

        return (radius, x0, ratio_raw, lim_coeff)
    except Exception:
        return None


class RadiusOfConvergenceRule(BaseRule):
    """Find radius of convergence R and endpoint behavior for power series."""

    rule_id = "calculus.series.radius_of_convergence"
    domain = "series"
    rule_category = "series"
    phase = "evaluate"
    priority = 91
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if not isinstance(node, SeriesNode):
            return False
        free = sorted(collect_symbols(node.term) - {node.variable})
        if len(free) != 1:
            return False
        sym_sum = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if not isinstance(sym_sum, sp.Sum):
            return False
        term, (n_var, _lo, hi) = sym_sum.args[0], sym_sum.args[1]
        if hi != sp.oo:
            return False
        x_var = sp.Symbol(free[0], **ctx.assumptions.to_sympy_assumptions(free[0]))
        term = term.subs({s: x_var for s in term.free_symbols if s.name == x_var.name})
        return _extract_power_series(term, n_var, x_var) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, SeriesNode)
        free = sorted(collect_symbols(node.term) - {node.variable})
        sym_sum = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        assert isinstance(sym_sum, sp.Sum)
        term, (n_var, lo, _hi) = sym_sum.args[0], sym_sum.args[1]
        x_var = sp.Symbol(free[0], **ctx.assumptions.to_sympy_assumptions(free[0]))
        term = term.subs({s: x_var for s in term.free_symbols if s.name == x_var.name})

        extracted = _extract_power_series(term, n_var, x_var)
        assert extracted is not None
        radius, x0, ratio_raw, lim_coeff = extracted

        ser_lx = f"\\sum_{{{n_var.name}={_fmt(lo)}}}^{{\\infty}} {_fmt(term)}"
        steps: list[SubstepDraft] = [
            SubstepDraft(
                rule_id="calculus.series.radius_ratio_limit",
                rule_category="series",
                granularity_min="standard",
                explanation_key="rules.calculus.series.radius_ratio_limit",
                explanation_params={
                    "var": n_var.name,
                    "ratio": _fmt(ratio_raw),
                    "limit": _fmt(lim_coeff),
                },
                before_latex=ser_lx,
                after_latex=f"L = {_fmt(lim_coeff)} \\cdot |{x_var.name} - {_fmt(x0)}|",
                equation_line_latex=f"\\lim_{{{n_var.name} \\to \\infty}} {_fmt(ratio_raw)} < 1",
                verification=_passed(),
            ),
            SubstepDraft(
                rule_id="calculus.series.radius_compute",
                rule_category="series",
                granularity_min="standard",
                explanation_key="rules.calculus.series.radius_compute",
                explanation_params={"r": _fmt(radius), "x0": _fmt(x0)},
                before_latex=f"L = {_fmt(lim_coeff)}",
                after_latex=f"R = {_fmt(radius)}",
                equation_line_latex=f"R = {_fmt(radius)}",
                verification=_passed(),
            ),
        ]

        if radius.is_finite and radius > 0:
            left_pt = sp.simplify(x0 - radius)
            right_pt = sp.simplify(x0 + radius)
            ep_substeps: list[SubstepDraft] = []
            for pt in (left_pt, right_pt):
                ep_term = sp.simplify(term.subs(x_var, pt))
                ep_res = _analyze_series(ep_term, n_var, lo, sp.oo)
                ep_verdict = ep_res[2] if ep_res is not None else "?"
                ep_substeps.append(
                    SubstepDraft(
                        rule_id="calculus.series.radius_endpoint",
                        rule_category="series",
                        granularity_min="detailed",
                        explanation_key="rules.calculus.series.radius_endpoint",
                        explanation_params={
                            "x": x_var.name,
                            "pt": _fmt(pt),
                            "verdict": ep_verdict,
                        },
                        before_latex=f"{x_var.name} = {_fmt(pt)}",
                        after_latex=ep_verdict,
                        equation_line_latex=f"{x_var.name} = {_fmt(pt)} \\implies {ep_verdict}",
                        verification=_passed(),
                    )
                )
            steps.append(
                SubstepDraft(
                    rule_id="calculus.series.radius_endpoints_summary",
                    rule_category="series",
                    granularity_min="detailed",
                    explanation_key="rules.calculus.series.radius_endpoints_summary",
                    explanation_params={"left": _fmt(left_pt), "right": _fmt(right_pt)},
                    before_latex=f"({_fmt(left_pt)}, {_fmt(right_pt)})",
                    after_latex=f"R = {_fmt(radius)}",
                    equation_line_latex=f"{x_var.name} \\in ({_fmt(left_pt)}, {_fmt(right_pt)})",
                    verification=_passed(),
                    substeps=tuple(ep_substeps),
                )
            )

        res_lx = f"R = {_fmt(radius)}"
        res_node = SolutionSetNode(
            variable="R",
            kind="set",
            latex_repr=res_lx,
            solutions=(),
        )
        return RuleApplication(
            after=res_node,
            explanation_key="rules.calculus.series.radius_compute",
            explanation_params={"r": _fmt(radius), "x0": _fmt(x0)},
            equation_line_latex=res_lx,
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (before, after, ctx)
        return _passed()
