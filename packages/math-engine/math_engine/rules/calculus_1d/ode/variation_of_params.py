"""Variation of parameters for non-homogeneous 2nd-order constant-coefficient ODEs."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.nodes import ExprNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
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
from math_engine.rules.calculus_1d.ode.second_order_const import (
    build_homogeneous_basis,
    extract_second_order_const,
)
from math_engine.verifier.ode_verifier import verify_ode_solution
from shared_schemas import VerificationResult


def solve_variation_of_params_ode(ode: ParsedOde) -> OdeSolutionPayload | None:
    """Solve y'' + p y' + q y = f(x) via Wronskian and variation of parameters."""
    extracted = extract_second_order_const(ode)
    if extracted is None:
        return None
    a, b, c, g_x = extracted
    if g_x == 0:
        return None
    x = ode.indep_var
    f_x = sp.simplify(g_x / a)
    r = sp.Symbol("r")
    char_poly = sp.expand(a * r**2 + b * r + c)

    y1, y2, delta_eval, roots_str, _kind, char_substeps = build_homogeneous_basis(a, b, c, x)
    wronskian = sp.simplify(y1 * sp.diff(y2, x) - y2 * sp.diff(y1, x))
    if wronskian == 0:
        return None

    u1_prime = sp.simplify(-y2 * f_x / wronskian)
    u2_prime = sp.simplify(y1 * f_x / wronskian)
    u1 = sp.integrate(u1_prime, x)
    u2 = sp.integrate(u2_prime, x)
    if u1.has(sp.Integral) or u2.has(sp.Integral):
        return None

    y_p = sp.simplify(u1 * y1 + u2 * y2)
    c1, c2 = sp.Symbol("C_1"), sp.Symbol("C_2")
    y_h = c1 * y1 + c2 * y2
    sol_expr = y_h + y_p

    ver = verify_ode_solution(ode.residual_func, sol_expr, x, ode.dep_func)
    if ver.status != "passed":
        return None

    u1_line = f"u_1({ode.indep_name}) = \\int \\left({fmt_sp(u1_prime)}\\right)d{ode.indep_name}"
    u2_line = f"u_2({ode.indep_name}) = \\int \\left({fmt_sp(u2_prime)}\\right)d{ode.indep_name}"
    u_substeps: tuple[SubstepDraft, ...] = (
        make_step(
            "calculus.ode.vop.u_integral",
            "rules.calculus.ode.vop.u_integral",
            {"idx": "1", "integrand": fmt_sp(u1_prime), "result": fmt_sp(u1)},
            u1_line,
            fmt_sp(u1),
            f"{u1_line} = {fmt_sp(u1)}",
            granularity_min="detailed",
            verification=passed_symbolic(),
        ),
        make_step(
            "calculus.ode.vop.u_integral",
            "rules.calculus.ode.vop.u_integral",
            {"idx": "2", "integrand": fmt_sp(u2_prime), "result": fmt_sp(u2)},
            u2_line,
            fmt_sp(u2),
            f"{u2_line} = {fmt_sp(u2)}",
            granularity_min="detailed",
            verification=passed_symbolic(),
        ),
    )

    norm_eq = (
        f"{ode.dep_name}'' + \\left({fmt_sp(sp.simplify(b / a))}\\right){ode.dep_name}'"
        f" + \\left({fmt_sp(sp.simplify(c / a))}\\right){ode.dep_name} = {fmt_sp(f_x)}"
    )
    steps = (
        make_step(
            "calculus.ode.classify",
            "rules.calculus.ode.classify_vop",
            {"f": fmt_sp(f_x)},
            ode.original_latex,
            norm_eq,
            norm_eq,
        ),
        make_step(
            "calculus.ode.characteristic_equation",
            "rules.calculus.ode.characteristic_equation",
            {
                "char_eq": f"{fmt_sp(char_poly)} = 0",
                "roots": roots_str,
                "delta": fmt_sp(delta_eval),
            },
            f"{fmt_sp(char_poly)} = 0",
            roots_str,
            f"{fmt_sp(char_poly)} = 0 \\implies {roots_str}",
            substeps=tuple(char_substeps),
        ),
        make_step(
            "calculus.ode.vop.wronskian",
            "rules.calculus.ode.vop.wronskian",
            {"y1": fmt_sp(y1), "y2": fmt_sp(y2), "w": fmt_sp(wronskian)},
            "W = y_1 y_2' - y_2 y_1'",
            f"W({ode.indep_name}) = {fmt_sp(wronskian)}",
            f"W({ode.indep_name}) = {fmt_sp(wronskian)}",
        ),
        make_step(
            "calculus.ode.vop.particular",
            "rules.calculus.ode.vop.particular",
            {"u1": fmt_sp(u1), "u2": fmt_sp(u2), "yp": fmt_sp(y_p)},
            f"{ode.dep_name}_p = u_1 y_1 + u_2 y_2",
            f"{ode.dep_name}_p({ode.indep_name}) = {fmt_sp(y_p)}",
            f"{ode.dep_name}_p({ode.indep_name}) = {fmt_sp(y_p)}",
            substeps=u_substeps,
        ),
        make_step(
            "calculus.ode.general_solution",
            "rules.calculus.ode.general_solution",
            {"dep": ode.dep_name, "indep": ode.indep_name, "sol": fmt_sp(sol_expr)},
            f"{ode.dep_name} = {ode.dep_name}_h + {ode.dep_name}_p",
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


class OdeVariationOfParamsRule(BaseRule):
    """Solve non-homogeneous 2nd-order ODEs by variation of parameters (Wronskian)."""

    rule_id = "calculus.ode.variation_of_params"
    domain = "ode"
    rule_category = "ode"
    phase = "evaluate"
    priority = 85
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        ode = parse_ode_equation(node, ctx)
        if ode is None:
            return False
        return solve_variation_of_params_ode(ode) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        ode = parse_ode_equation(node, ctx)
        assert ode is not None
        payload = solve_variation_of_params_ode(ode)
        assert payload is not None
        return RuleApplication(
            after=payload.result_node,
            explanation_key="rules.calculus.ode.classify_vop",
            explanation_params={"f": ""},
            equation_line_latex=payload.steps[-1].equation_line_latex,
            steps_override=payload.steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (after,)
        ode = parse_ode_equation(before, ctx)
        if ode is None:
            return passed_ode()
        payload = solve_variation_of_params_ode(ode)
        if payload is None:
            return VerificationResult(
                method="ode_substitution",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_ode_solution(ode.residual_func, payload.expr, ode.indep_var, ode.dep_func)
