"""First-order linear ODE solver via integrating factor: y' + p(x) y = q(x)."""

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


def extract_linear_first(ode: ParsedOde) -> tuple[Any, Any] | None:
    """Return (p(x), q(x)) if ode is y' + p(x)*y = q(x), else None."""
    if ode.order != 1:
        return None
    y, yp = ode.dep_sym, ode.yp_sym
    res = sp.expand(ode.residual_sym)
    if not res.is_polynomial(yp) or not res.is_polynomial(y):
        return None
    poly_yp = sp.Poly(res, yp)
    if poly_yp.degree() != 1:
        return None
    a_coeff = poly_yp.coeff_monomial(yp)
    rest = poly_yp.coeff_monomial(1)
    if a_coeff == 0 or y in a_coeff.free_symbols:
        return None
    poly_y = sp.Poly(rest, y)
    if poly_y.degree() > 1:
        return None
    p_x = sp.simplify(poly_y.coeff_monomial(y) / a_coeff)
    q_x = sp.simplify(-poly_y.coeff_monomial(1) / a_coeff)
    if y in p_x.free_symbols or y in q_x.free_symbols:
        return None
    return (p_x, q_x)


def solve_linear_first_ode(ode: ParsedOde) -> OdeSolutionPayload | None:
    """Solve y' + p(x) y = q(x) using integrating factor mu(x) = exp(int p(x) dx)."""
    extracted = extract_linear_first(ode)
    if extracted is None:
        return None
    p_x, q_x = extracted
    x = ode.indep_var
    y_sym = ode.dep_sym

    p_int = sp.integrate(p_x, x)
    if p_int.has(sp.Integral):
        return None
    mu = sp.simplify(sp.exp(p_int))
    rhs_scaled = sp.simplify(mu * q_x)
    rhs_int = sp.integrate(rhs_scaled, x)
    if rhs_int.has(sp.Integral):
        return None

    c1 = sp.Symbol("C_1")
    sol_expr = sp.simplify((rhs_int + c1) / mu)
    ver = verify_ode_solution(ode.residual_func, sol_expr, x, ode.dep_func)
    if ver.status != "passed":
        return None

    std_lhs = f"{ode.dep_name}' + \\left({fmt_sp(p_x)}\\right){ode.dep_name}"
    std_eq = f"{std_lhs} = {fmt_sp(q_x)}"

    mu_substeps = (
        make_step(
            "calculus.ode.linear.integrate_p",
            "rules.calculus.ode.linear.integrate_p",
            {"p": fmt_sp(p_x), "var": ode.indep_name, "result": fmt_sp(p_int)},
            f"\\int {fmt_sp(p_x)}\\,d{ode.indep_name}",
            fmt_sp(p_int),
            f"\\int {fmt_sp(p_x)}\\,d{ode.indep_name} = {fmt_sp(p_int)}",
            granularity_min="detailed",
            verification=passed_symbolic(),
        ),
    )

    prod_lhs = f"\\frac{{d}}{{d{ode.indep_name}}}\\left({fmt_sp(mu * y_sym)}\\right)"
    mu_line = (
        f"\\mu({ode.indep_name}) = e^{{\\int {fmt_sp(p_x)}\\,d{ode.indep_name}}} = {fmt_sp(mu)}"
    )
    int_line = (
        f"{fmt_sp(mu * y_sym)} = \\int {fmt_sp(rhs_scaled)}\\,d{ode.indep_name}"
        f" = {fmt_sp(rhs_int)} + C_1"
    )
    steps = (
        make_step(
            "calculus.ode.classify",
            "rules.calculus.ode.classify_linear_first",
            {"p": fmt_sp(p_x), "q": fmt_sp(q_x)},
            ode.original_latex,
            std_eq,
            std_eq,
        ),
        make_step(
            "calculus.ode.linear.integrating_factor",
            "rules.calculus.ode.linear.integrating_factor",
            {"p": fmt_sp(p_x), "mu": fmt_sp(mu), "var": ode.indep_name},
            f"\\mu({ode.indep_name}) = e^{{\\int {fmt_sp(p_x)}\\,d{ode.indep_name}}}",
            f"\\mu({ode.indep_name}) = {fmt_sp(mu)}",
            mu_line,
            substeps=mu_substeps,
        ),
        make_step(
            "calculus.ode.linear.multiply_mu",
            "rules.calculus.ode.linear.multiply_mu",
            {
                "mu": fmt_sp(mu),
                "var": ode.indep_name,
                "dep": ode.dep_name,
                "rhs": fmt_sp(rhs_scaled),
            },
            std_eq,
            f"{prod_lhs} = {fmt_sp(rhs_scaled)}",
            f"{prod_lhs} = {fmt_sp(rhs_scaled)}",
        ),
        make_step(
            "calculus.ode.linear.integrate_both",
            "rules.calculus.ode.linear.integrate_both",
            {"mu": fmt_sp(mu), "rhs": fmt_sp(rhs_scaled), "int_rhs": fmt_sp(rhs_int)},
            f"{prod_lhs} = {fmt_sp(rhs_scaled)}",
            f"{fmt_sp(mu * y_sym)} = {fmt_sp(rhs_int)} + C_1",
            int_line,
        ),
        make_step(
            "calculus.ode.linear.isolate_y",
            "rules.calculus.ode.linear.isolate_y",
            {"dep": ode.dep_name, "indep": ode.indep_name, "sol": fmt_sp(sol_expr)},
            f"{fmt_sp(mu * y_sym)} = {fmt_sp(rhs_int)} + C_1",
            f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(sol_expr)}",
            f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(sol_expr)}",
            verification=ver,
        ),
    )

    return OdeSolutionPayload(
        expr=sol_expr,
        implicit=False,
        steps=steps,
        result_node=build_ode_result_node(ode.dep_name, ode.indep_name, sol_expr),
    )


class OdeLinearFirstOrderRule(BaseRule):
    """Solve 1st-order linear ODEs via integrating factor."""

    rule_id = "calculus.ode.linear_first_order"
    domain = "ode"
    rule_category = "ode"
    phase = "evaluate"
    priority = 90
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        ode = parse_ode_equation(node, ctx)
        if ode is None:
            return False
        extracted = extract_linear_first(ode)
        if extracted is None:
            return False
        p_x, q_x = extracted
        # Pure y' = q(x) and homogeneous y' + p(x)y = 0 go cleanly to separable.
        return bool(p_x != 0 and q_x != 0) and solve_linear_first_ode(ode) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        ode = parse_ode_equation(node, ctx)
        assert ode is not None
        payload = solve_linear_first_ode(ode)
        assert payload is not None
        return RuleApplication(
            after=payload.result_node,
            explanation_key="rules.calculus.ode.classify_linear_first",
            explanation_params={"p": "", "q": ""},
            equation_line_latex=payload.steps[-1].equation_line_latex,
            steps_override=payload.steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (after,)
        ode = parse_ode_equation(before, ctx)
        if ode is None:
            return passed_ode()
        payload = solve_linear_first_ode(ode)
        if payload is None:
            return VerificationResult(
                method="ode_substitution",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_ode_solution(ode.residual_func, payload.expr, ode.indep_var, ode.dep_func)
