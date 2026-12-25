"""Exact first-order ODE solver: M(x,y) dx + N(x,y) dy = 0 with dM/dy = dN/dx."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext
from math_engine.rules.calculus_1d.ode._helpers import (
    OdeSolutionPayload,
    ParsedOde,
    build_ode_result_node,
    fmt_sp,
    make_step,
    parse_ode_equation,
    passed_ode,
    passed_symbolic,
)
from math_engine.verifier.ode_verifier import verify_ode_solution
from shared_schemas import VerificationResult


def _extract_exact(ode: ParsedOde) -> tuple[Any, Any] | None:
    """Return (M(x, y), N(x, y)) if M + N*y' = 0 is exact (dM/dy == dN/dx)."""
    if ode.order != 1:
        return None
    x, y, yp = ode.indep_var, ode.dep_sym, ode.yp_sym
    res = sp.expand(ode.residual_sym)
    if not res.is_polynomial(yp):
        return None
    poly_yp = sp.Poly(res, yp)
    if poly_yp.degree() != 1:
        return None
    n_expr = sp.simplify(poly_yp.coeff_monomial(yp))
    m_expr = sp.simplify(poly_yp.coeff_monomial(1))
    # Skip trivial linear/separable where N depends only on x and M only on y-linear?
    # Only fire exact when both M and N genuinely couple x and y.
    if not (y in m_expr.free_symbols and x in n_expr.free_symbols):
        return None
    dm_dy = sp.diff(m_expr, y)
    dn_dx = sp.diff(n_expr, x)
    if sp.simplify(dm_dy - dn_dx) != 0:
        return None
    return (m_expr, n_expr)


def solve_exact_ode(ode: ParsedOde) -> OdeSolutionPayload | None:
    """Solve M(x, y) dx + N(x, y) dy = 0 by reconstructing the potential Psi(x, y)."""
    extracted = _extract_exact(ode)
    if extracted is None:
        return None
    m_expr, n_expr = extracted
    x, y = ode.indep_var, ode.dep_sym

    dm_dy = sp.simplify(sp.diff(m_expr, y))
    dn_dx = sp.simplify(sp.diff(n_expr, x))
    psi_part = sp.integrate(m_expr, x)
    if psi_part.has(sp.Integral):
        return None
    h_prime = sp.simplify(n_expr - sp.diff(psi_part, y))
    if x in h_prime.free_symbols:
        return None
    h_y = sp.integrate(h_prime, y)
    if h_y.has(sp.Integral):
        return None
    psi = sp.simplify(psi_part + h_y)

    ver = verify_ode_solution(
        ode.residual_func,
        psi,
        x,
        ode.dep_func,
        implicit=True,
        m_expr=m_expr,
        n_expr=n_expr,
        dep_sym=y,
    )
    if ver.status != "passed":
        return None

    exact_substeps = (
        make_step(
            "calculus.ode.exact.partial_m",
            "rules.calculus.ode.exact.partial_m",
            {"m": fmt_sp(m_expr), "dep": ode.dep_name, "result": fmt_sp(dm_dy)},
            f"\\frac{{\\partial}}{{\\partial {ode.dep_name}}}\\left({fmt_sp(m_expr)}\\right)",
            fmt_sp(dm_dy),
            f"\\frac{{\\partial M}}{{\\partial {ode.dep_name}}} = {fmt_sp(dm_dy)}",
            granularity_min="detailed",
            verification=passed_symbolic(),
        ),
        make_step(
            "calculus.ode.exact.partial_n",
            "rules.calculus.ode.exact.partial_n",
            {"n": fmt_sp(n_expr), "indep": ode.indep_name, "result": fmt_sp(dn_dx)},
            f"\\frac{{\\partial}}{{\\partial {ode.indep_name}}}\\left({fmt_sp(n_expr)}\\right)",
            fmt_sp(dn_dx),
            f"\\frac{{\\partial N}}{{\\partial {ode.indep_name}}} = {fmt_sp(dn_dx)}",
            granularity_min="detailed",
            verification=passed_symbolic(),
        ),
    )

    exact_eq = (
        f"\\left({fmt_sp(m_expr)}\\right)d{ode.indep_name} "
        f"+ \\left({fmt_sp(n_expr)}\\right)d{ode.dep_name} = 0"
    )
    check_before = (
        f"\\frac{{\\partial M}}{{\\partial {ode.dep_name}}} "
        f"\\stackrel{{?}}{{=}} \\frac{{\\partial N}}{{\\partial {ode.indep_name}}}"
    )
    check_line = (
        f"\\frac{{\\partial M}}{{\\partial {ode.dep_name}}} "
        f"= \\frac{{\\partial N}}{{\\partial {ode.indep_name}}} = {fmt_sp(dm_dy)}"
    )
    steps = (
        make_step(
            "calculus.ode.classify",
            "rules.calculus.ode.classify_exact",
            {"m": fmt_sp(m_expr), "n": fmt_sp(n_expr)},
            ode.original_latex,
            exact_eq,
            exact_eq,
        ),
        make_step(
            "calculus.ode.exact.check_condition",
            "rules.calculus.ode.exact.check_condition",
            {"dm_dy": fmt_sp(dm_dy), "dn_dx": fmt_sp(dn_dx)},
            check_before,
            f"{fmt_sp(dm_dy)} = {fmt_sp(dn_dx)}",
            check_line,
            substeps=exact_substeps,
        ),
        make_step(
            "calculus.ode.exact.integrate_m",
            "rules.calculus.ode.exact.integrate_m",
            {"m": fmt_sp(m_expr), "psi_part": fmt_sp(psi_part), "dep": ode.dep_name},
            f"\\Psi = \\int \\left({fmt_sp(m_expr)}\\right)d{ode.indep_name} + h({ode.dep_name})",
            f"\\Psi = {fmt_sp(psi_part)} + h({ode.dep_name})",
            f"\\Psi({ode.indep_name}, {ode.dep_name}) = {fmt_sp(psi_part)} + h({ode.dep_name})",
        ),
        make_step(
            "calculus.ode.exact.find_h",
            "rules.calculus.ode.exact.find_h",
            {"h_prime": fmt_sp(h_prime), "h_y": fmt_sp(h_y), "dep": ode.dep_name},
            f"h'({ode.dep_name}) = {fmt_sp(h_prime)}",
            f"h({ode.dep_name}) = {fmt_sp(h_y)}",
            f"h'({ode.dep_name}) = {fmt_sp(h_prime)} \\implies h({ode.dep_name}) = {fmt_sp(h_y)}",
        ),
        make_step(
            "calculus.ode.exact.solution",
            "rules.calculus.ode.exact.solution",
            {"psi": fmt_sp(psi)},
            f"\\Psi({ode.indep_name}, {ode.dep_name}) = {fmt_sp(psi)}",
            f"{fmt_sp(psi)} = C_1",
            f"{fmt_sp(psi)} = C_1",
            verification=ver,
        ),
    )

    return OdeSolutionPayload(
        expr=psi,
        implicit=True,
        steps=steps,
        result_node=build_ode_result_node(ode.dep_name, ode.indep_name, psi, implicit=True),
        m_expr=m_expr,
        n_expr=n_expr,
    )


class OdeExactRule(BaseRule):
    """Solve exact 1st-order ODEs M(x,y)dx + N(x,y)dy = 0."""

    rule_id = "calculus.ode.exact"
    domain = "ode"
    rule_category = "ode"
    phase = "evaluate"
    priority = 92
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        ode = parse_ode_equation(node, ctx)
        if ode is None:
            return False
        return solve_exact_ode(ode) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        ode = parse_ode_equation(node, ctx)
        assert ode is not None
        payload = solve_exact_ode(ode)
        assert payload is not None
        return RuleApplication(
            after=payload.result_node,
            explanation_key="rules.calculus.ode.classify_exact",
            explanation_params={"m": "", "n": ""},
            equation_line_latex=payload.steps[-1].equation_line_latex,
            steps_override=payload.steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (after,)
        ode = parse_ode_equation(before, ctx)
        if ode is None:
            return passed_ode()
        payload = solve_exact_ode(ode)
        if payload is None:
            return VerificationResult(
                method="ode_substitution",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_ode_solution(
            ode.residual_func,
            payload.expr,
            ode.indep_var,
            ode.dep_func,
            implicit=True,
            m_expr=payload.m_expr,
            n_expr=payload.n_expr,
            dep_sym=ode.dep_sym,
        )
