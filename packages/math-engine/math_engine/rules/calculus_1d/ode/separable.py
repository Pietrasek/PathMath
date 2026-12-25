"""First-order separable ODE solver: y' = f(x) g(y)."""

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


def _factor_separable(rhs: Any, x: sp.Symbol, y: sp.Symbol) -> tuple[Any, Any] | None:
    """Split rhs(x, y) into (f(x), g(y)) if separable, else None."""
    factored = sp.factor(sp.cancel(rhs))
    num, den = sp.fraction(factored)
    f_part = sp.Integer(1)
    g_part = sp.Integer(1)

    for fac in sp.Mul.make_args(num):
        has_x = x in fac.free_symbols
        has_y = y in fac.free_symbols
        if has_x and has_y:
            return None
        if has_y:
            g_part *= fac
        else:
            f_part *= fac

    for fac in sp.Mul.make_args(den):
        has_x = x in fac.free_symbols
        has_y = y in fac.free_symbols
        if has_x and has_y:
            return None
        if has_y:
            g_part /= fac
        else:
            f_part /= fac

    if g_part == 0 or not (y in g_part.free_symbols or y in rhs.free_symbols):
        # y' = f(x) is also separable with g(y) = 1
        return (sp.simplify(f_part), sp.Integer(1))
    return (sp.simplify(f_part), sp.simplify(g_part))


def solve_separable_ode(ode: ParsedOde) -> OdeSolutionPayload | None:
    """Solve a 1st-order separable ODE step by step."""
    if ode.order != 1:
        return None
    x, y, yp = ode.indep_var, ode.dep_sym, ode.yp_sym
    poly = sp.Poly(ode.residual_sym, yp) if ode.residual_sym.is_polynomial(yp) else None
    if poly is None or poly.degree() != 1:
        return None
    a_coeff, b_coeff = poly.all_coeffs()
    if a_coeff == 0:
        return None
    rhs = sp.simplify(-b_coeff / a_coeff)
    split = _factor_separable(rhs, x, y)
    if split is None:
        return None
    f_x, g_y = split
    inv_g_y = sp.simplify(1 / g_y)
    lhs_int = sp.integrate(inv_g_y, y)
    rhs_int = sp.integrate(f_x, x)
    if lhs_int.has(sp.Integral) or rhs_int.has(sp.Integral):
        return None

    c1 = sp.Symbol("C_1")
    steps = [
        make_step(
            "calculus.ode.classify",
            "rules.calculus.ode.classify_separable",
            {"ode": ode.original_latex},
            ode.original_latex,
            f"\\frac{{d{ode.dep_name}}}{{d{ode.indep_name}}} = {fmt_sp(rhs)}",
            f"\\frac{{d{ode.dep_name}}}{{d{ode.indep_name}}} = {fmt_sp(rhs)}",
        ),
        make_step(
            "calculus.ode.separable.separate",
            "rules.calculus.ode.separable.separate",
            {"lhs_integrand": fmt_sp(inv_g_y), "rhs_integrand": fmt_sp(f_x)},
            f"\\frac{{d{ode.dep_name}}}{{d{ode.indep_name}}} = {fmt_sp(rhs)}",
            f"{fmt_sp(inv_g_y)}\\,d{ode.dep_name} = {fmt_sp(f_x)}\\,d{ode.indep_name}",
            f"{fmt_sp(inv_g_y)}\\,d{ode.dep_name} = {fmt_sp(f_x)}\\,d{ode.indep_name}",
            domain_conditions_added=(f"{fmt_sp(g_y)} \\neq 0",) if g_y != 1 else (),
        ),
    ]

    sub_ints = (
        make_step(
            "calculus.ode.separable.integrate_side",
            "rules.calculus.ode.separable.integrate_side",
            {"var": ode.dep_name, "integrand": fmt_sp(inv_g_y), "result": fmt_sp(lhs_int)},
            f"\\int {fmt_sp(inv_g_y)}\\,d{ode.dep_name}",
            fmt_sp(lhs_int),
            f"\\int {fmt_sp(inv_g_y)}\\,d{ode.dep_name} = {fmt_sp(lhs_int)}",
            granularity_min="detailed",
            verification=passed_symbolic(),
        ),
        make_step(
            "calculus.ode.separable.integrate_side",
            "rules.calculus.ode.separable.integrate_side",
            {"var": ode.indep_name, "integrand": fmt_sp(f_x), "result": f"{fmt_sp(rhs_int)} + C_1"},
            f"\\int {fmt_sp(f_x)}\\,d{ode.indep_name}",
            f"{fmt_sp(rhs_int)} + C_1",
            f"\\int {fmt_sp(f_x)}\\,d{ode.indep_name} = {fmt_sp(rhs_int)} + C_1",
            granularity_min="detailed",
            verification=passed_symbolic(),
        ),
    )
    steps.append(
        make_step(
            "calculus.ode.separable.integrate_both",
            "rules.calculus.ode.separable.integrate_both",
            {"lhs": fmt_sp(lhs_int), "rhs": fmt_sp(rhs_int)},
            f"{fmt_sp(inv_g_y)}\\,d{ode.dep_name} = {fmt_sp(f_x)}\\,d{ode.indep_name}",
            f"{fmt_sp(lhs_int)} = {fmt_sp(rhs_int)} + C_1",
            f"{fmt_sp(lhs_int)} = {fmt_sp(rhs_int)} + C_1",
            substeps=sub_ints,
        )
    )

    domain_conds: tuple[str, ...] = (f"{fmt_sp(g_y)} \\neq 0",) if g_y != 1 else ()
    # Attempt explicit solution y(x) = ...
    try:
        sols = sp.solve(sp.Eq(lhs_int, rhs_int + c1), y)
    except Exception:
        sols = []

    if len(sols) == 1 and not sols[0].has(sp.I):
        explicit_expr = sp.simplify(sols[0])
        # Clean exp(C_1) -> C_1 when C_1 appears purely as positive multiplicative factor
        exp_c1 = sp.exp(c1)
        if explicit_expr.has(exp_c1):
            explicit_expr = explicit_expr.subs(exp_c1, c1)
        res_node = build_ode_result_node(ode.dep_name, ode.indep_name, explicit_expr)
        ver = verify_ode_solution(ode.residual_func, explicit_expr, x, ode.dep_func)
        if ver.status == "passed":
            steps.append(
                make_step(
                    "calculus.ode.separable.solve_for_y",
                    "rules.calculus.ode.separable.solve_for_y",
                    {"dep": ode.dep_name, "indep": ode.indep_name, "sol": fmt_sp(explicit_expr)},
                    f"{fmt_sp(lhs_int)} = {fmt_sp(rhs_int)} + C_1",
                    f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(explicit_expr)}",
                    f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(explicit_expr)}",
                    verification=ver,
                )
            )
            return OdeSolutionPayload(
                expr=explicit_expr,
                implicit=False,
                steps=tuple(steps),
                result_node=res_node,
                domain_conditions=domain_conds,
            )

    # Implicit solution Psi(x, y) = C_1
    psi_expr = sp.simplify(lhs_int - rhs_int)
    res_node = build_ode_result_node(ode.dep_name, ode.indep_name, psi_expr, implicit=True)
    ver_imp = verify_ode_solution(
        ode.residual_func,
        psi_expr,
        x,
        ode.dep_func,
        implicit=True,
        m_expr=-f_x,
        n_expr=inv_g_y,
        dep_sym=y,
    )
    if ver_imp.status != "passed":
        return None
    steps.append(
        make_step(
            "calculus.ode.separable.implicit",
            "rules.calculus.ode.separable.implicit",
            {"psi": fmt_sp(psi_expr)},
            f"{fmt_sp(lhs_int)} = {fmt_sp(rhs_int)} + C_1",
            f"{fmt_sp(psi_expr)} = C_1",
            f"{fmt_sp(psi_expr)} = C_1",
            verification=ver_imp,
        )
    )
    return OdeSolutionPayload(
        expr=psi_expr,
        implicit=True,
        steps=tuple(steps),
        result_node=res_node,
        domain_conditions=domain_conds,
        m_expr=-f_x,
        n_expr=inv_g_y,
    )


class OdeSeparableRule(BaseRule):
    """Solve 1st-order separable ODEs step by step."""

    rule_id = "calculus.ode.separable"
    domain = "ode"
    rule_category = "ode"
    phase = "evaluate"
    priority = 88
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        ode = parse_ode_equation(node, ctx)
        if ode is None:
            return False
        return solve_separable_ode(ode) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        ode = parse_ode_equation(node, ctx)
        assert ode is not None
        payload = solve_separable_ode(ode)
        assert payload is not None
        return RuleApplication(
            after=payload.result_node,
            explanation_key="rules.calculus.ode.classify_separable",
            explanation_params={"ode": ode.original_latex},
            equation_line_latex=payload.steps[-1].equation_line_latex,
            domain_conditions_added=payload.domain_conditions,
            steps_override=payload.steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (before, after, ctx)
        ode = parse_ode_equation(before, ctx)
        if ode is None:
            return passed_ode()
        payload = solve_separable_ode(ode)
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
            implicit=payload.implicit,
            m_expr=payload.m_expr,
            n_expr=payload.n_expr,
            dep_sym=ode.dep_sym,
        )
