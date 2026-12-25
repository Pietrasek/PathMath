"""Bernoulli ODE solver: y' + p(x) y = q(x) y^n via substitution v = y^{1-n}."""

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


def _extract_bernoulli(ode: ParsedOde) -> tuple[Any, Any, Any] | None:
    """Return (p(x), q(x), n) if ode is y' + p(x)*y = q(x)*y^n with n not in {0, 1}."""
    if ode.order != 1:
        return None
    y, yp = ode.dep_sym, ode.yp_sym
    res = sp.expand(ode.residual_sym)
    if not res.is_polynomial(yp):
        return None
    poly_yp = sp.Poly(res, yp)
    if poly_yp.degree() != 1:
        return None
    a_coeff = poly_yp.coeff_monomial(yp)
    rest = sp.expand(poly_yp.coeff_monomial(1) / a_coeff)
    if y in a_coeff.free_symbols:
        return None

    # Gather terms by power of y
    p_terms: list[Any] = []
    q_power_map: dict[Any, Any] = {}
    for term in sp.Add.make_args(rest):
        if y not in term.free_symbols:
            return None  # constant term w.r.t. y means not Bernoulli
        coeff, y_part = term.as_independent(y, as_Add=False)
        if y_part == y:
            p_terms.append(coeff)
        elif isinstance(y_part, sp.Pow) and y_part.base == y and y not in y_part.exp.free_symbols:
            exp_val = sp.simplify(y_part.exp)
            if exp_val in (0, 1):
                return None
            q_power_map[exp_val] = q_power_map.get(exp_val, 0) + coeff
        else:
            return None

    if len(q_power_map) != 1:
        return None
    n_val, q_neg = next(iter(q_power_map.items()))
    p_x = sp.simplify(sum(p_terms, sp.Integer(0)))
    q_x = sp.simplify(-q_neg)
    if p_x == 0 or q_x == 0:
        return None
    return (p_x, q_x, n_val)


def solve_bernoulli_ode(ode: ParsedOde) -> OdeSolutionPayload | None:
    """Solve y' + p(x) y = q(x) y^n using substitution v = y^{1-n}."""
    extracted = _extract_bernoulli(ode)
    if extracted is None:
        return None
    p_x, q_x, n_val = extracted
    x = ode.indep_var
    v_sym = sp.Symbol("v", real=True)
    one_minus_n = sp.simplify(1 - n_val)
    p_v = sp.simplify(one_minus_n * p_x)
    q_v = sp.simplify(one_minus_n * q_x)

    p_int = sp.integrate(p_v, x)
    if p_int.has(sp.Integral):
        return None
    mu = sp.simplify(sp.exp(p_int))
    rhs_int = sp.integrate(sp.simplify(mu * q_v), x)
    if rhs_int.has(sp.Integral):
        return None

    c1 = sp.Symbol("C_1")
    v_expr = sp.simplify((rhs_int + c1) / mu)
    sol_expr = sp.simplify(v_expr ** (1 / one_minus_n))
    ver = verify_ode_solution(ode.residual_func, sol_expr, x, ode.dep_func)
    if ver.status != "passed":
        return None

    bern_eq = (
        f"{ode.dep_name}' + \\left({fmt_sp(p_x)}\\right){ode.dep_name}"
        f" = \\left({fmt_sp(q_x)}\\right){ode.dep_name}^{{{fmt_sp(n_val)}}}"
    )
    steps = (
        make_step(
            "calculus.ode.classify",
            "rules.calculus.ode.classify_bernoulli",
            {"p": fmt_sp(p_x), "q": fmt_sp(q_x), "n": fmt_sp(n_val)},
            ode.original_latex,
            bern_eq,
            bern_eq,
            domain_conditions_added=(f"{ode.dep_name} \\neq 0",),
        ),
        make_step(
            "calculus.ode.bernoulli.substitute",
            "rules.calculus.ode.bernoulli.substitute",
            {"dep": ode.dep_name, "exp": fmt_sp(one_minus_n)},
            f"v = {ode.dep_name}^{{{fmt_sp(one_minus_n)}}}",
            f"v' + \\left({fmt_sp(p_v)}\\right)v = {fmt_sp(q_v)}",
            f"v' + \\left({fmt_sp(p_v)}\\right)v = {fmt_sp(q_v)}",
        ),
        make_step(
            "calculus.ode.linear.integrating_factor",
            "rules.calculus.ode.linear.integrating_factor",
            {"p": fmt_sp(p_v), "mu": fmt_sp(mu), "var": ode.indep_name},
            f"\\mu({ode.indep_name}) = e^{{\\int {fmt_sp(p_v)}\\,d{ode.indep_name}}}",
            f"\\mu({ode.indep_name}) = {fmt_sp(mu)}",
            f"\\mu({ode.indep_name}) = {fmt_sp(mu)}",
            verification=passed_symbolic(),
        ),
        make_step(
            "calculus.ode.bernoulli.solve_v",
            "rules.calculus.ode.bernoulli.solve_v",
            {"v_expr": fmt_sp(v_expr)},
            f"{fmt_sp(mu * v_sym)} = {fmt_sp(rhs_int)} + C_1",
            f"v({ode.indep_name}) = {fmt_sp(v_expr)}",
            f"v({ode.indep_name}) = {fmt_sp(v_expr)}",
            verification=passed_symbolic(),
        ),
        make_step(
            "calculus.ode.bernoulli.back_substitute",
            "rules.calculus.ode.bernoulli.back_substitute",
            {"dep": ode.dep_name, "indep": ode.indep_name, "sol": fmt_sp(sol_expr)},
            f"{ode.dep_name}^{{{fmt_sp(one_minus_n)}}} = {fmt_sp(v_expr)}",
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
        domain_conditions=(f"{ode.dep_name} \\neq 0",),
    )


class OdeBernoulliRule(BaseRule):
    """Solve Bernoulli 1st-order ODEs via substitution v = y^{1-n}."""

    rule_id = "calculus.ode.bernoulli"
    domain = "ode"
    rule_category = "ode"
    phase = "evaluate"
    priority = 86
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        ode = parse_ode_equation(node, ctx)
        if ode is None:
            return False
        return solve_bernoulli_ode(ode) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        ode = parse_ode_equation(node, ctx)
        assert ode is not None
        payload = solve_bernoulli_ode(ode)
        assert payload is not None
        return RuleApplication(
            after=payload.result_node,
            explanation_key="rules.calculus.ode.classify_bernoulli",
            explanation_params={"p": "", "q": "", "n": ""},
            equation_line_latex=payload.steps[-1].equation_line_latex,
            domain_conditions_added=payload.domain_conditions,
            steps_override=payload.steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (after,)
        ode = parse_ode_equation(before, ctx)
        if ode is None:
            return passed_ode()
        payload = solve_bernoulli_ode(ode)
        if payload is None:
            return VerificationResult(
                method="ode_substitution",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_ode_solution(ode.residual_func, payload.expr, ode.indep_var, ode.dep_func)
