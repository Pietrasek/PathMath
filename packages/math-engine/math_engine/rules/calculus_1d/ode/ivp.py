"""Initial Value Problem (IVP / Cauchy problem) solver wrapping ODE general solvers."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.calculus_1d.ode._helpers import (
    OdeSolutionPayload,
    ParsedOde,
    build_ode_result_node,
    extract_c_symbols,
    fmt_sp,
    make_step,
    parse_ivp_system,
    passed_ode,
    passed_symbolic,
)
from math_engine.rules.calculus_1d.ode.bernoulli import solve_bernoulli_ode
from math_engine.rules.calculus_1d.ode.exact import solve_exact_ode
from math_engine.rules.calculus_1d.ode.linear_first import (
    extract_linear_first,
    solve_linear_first_ode,
)
from math_engine.rules.calculus_1d.ode.second_order_const import solve_second_order_const_ode
from math_engine.rules.calculus_1d.ode.separable import solve_separable_ode
from math_engine.rules.calculus_1d.ode.variation_of_params import solve_variation_of_params_ode
from math_engine.verifier.ode_verifier import InitialCondition, verify_ode_solution
from shared_schemas import VerificationResult


def _solve_general(ode: ParsedOde) -> OdeSolutionPayload | None:
    if ode.order == 2:
        return solve_second_order_const_ode(ode) or solve_variation_of_params_ode(ode)
    exact = solve_exact_ode(ode)
    if exact is not None:
        return exact
    lin = extract_linear_first(ode)
    if lin is not None and lin[0] != 0:
        res = solve_linear_first_ode(ode)
        if res is not None:
            return res
    sep = solve_separable_ode(ode)
    if sep is not None:
        return sep
    return solve_bernoulli_ode(ode)


def _solve_ivp(ode: ParsedOde, ics: list[InitialCondition]) -> OdeSolutionPayload | None:
    general = _solve_general(ode)
    if general is None or general.implicit:
        return None
    x = ode.indep_var
    sol_expr = general.expr
    c_syms = extract_c_symbols(sol_expr)
    if not c_syms:
        return None

    extra_steps: list[SubstepDraft] = []
    if any(ic.order >= 1 for ic in ics):
        y_prime = sp.expand(sp.diff(sol_expr, x))
        extra_steps.append(
            make_step(
                "calculus.ode.ivp.differentiate",
                "rules.calculus.ode.ivp.differentiate",
                {"dep": ode.dep_name, "indep": ode.indep_name, "deriv": fmt_sp(y_prime)},
                f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(sol_expr)}",
                f"{ode.dep_name}'({ode.indep_name}) = {fmt_sp(y_prime)}",
                f"{ode.dep_name}'({ode.indep_name}) = {fmt_sp(y_prime)}",
                verification=passed_symbolic(),
            )
        )

    ic_eqs: list[Any] = []
    ic_substeps: list[SubstepDraft] = []
    for ic in ics:
        primes = "'" * ic.order
        deriv_expr = sol_expr if ic.order == 0 else sp.expand(sp.diff(sol_expr, x, ic.order))
        lhs_val = sp.simplify(deriv_expr.subs(x, ic.x0))
        ic_eqs.append(sp.Eq(lhs_val, ic.y0))
        ic_label = f"{ode.dep_name}{primes}({fmt_sp(ic.x0)}) = {fmt_sp(ic.y0)}"
        ic_substeps.append(
            make_step(
                "calculus.ode.ivp.substitute_ic",
                "rules.calculus.ode.ivp.substitute_ic",
                {"ic": ic_label, "eq": f"{fmt_sp(lhs_val)} = {fmt_sp(ic.y0)}"},
                ic_label,
                f"{fmt_sp(lhs_val)} = {fmt_sp(ic.y0)}",
                f"{ode.dep_name}{primes}({fmt_sp(ic.x0)}) = {fmt_sp(lhs_val)} = {fmt_sp(ic.y0)}",
                granularity_min="detailed",
                verification=passed_symbolic(),
            )
        )

    const_sol = sp.solve(ic_eqs, c_syms, dict=True)
    if not const_sol:
        return None
    chosen = const_sol[0]
    subs_map = {c: sp.simplify(chosen[c]) for c in c_syms if c in chosen}
    if len(subs_map) != len(c_syms):
        return None

    # Explicit algebraic elimination substep for C_1, C_2 (or direct isolation for C_1)
    if len(c_syms) == 2 and len(ic_eqs) >= 2:
        c1, c2 = c_syms
        eq1, eq2 = ic_eqs[0], ic_eqs[1]
        c1_expr_list = sp.solve(eq1, c1)
        if c1_expr_list:
            c1_expr = sp.simplify(c1_expr_list[0])
            eq2_sub = sp.Eq(sp.simplify(eq2.lhs.subs(c1, c1_expr)), sp.simplify(eq2.rhs))
            elim_line = (
                f"{fmt_sp(c1)} = {fmt_sp(c1_expr)} \\implies "
                f"{fmt_sp(eq2_sub.lhs)} = {fmt_sp(eq2_sub.rhs)} \\implies "
                f"{fmt_sp(c2)} = {fmt_sp(subs_map[c2])}, \\; "
                f"{fmt_sp(c1)} = {fmt_sp(subs_map[c1])}"
            )
        else:
            elim_line = (
                f"{fmt_sp(c1)} = {fmt_sp(subs_map[c1])}, \\; {fmt_sp(c2)} = {fmt_sp(subs_map[c2])}"
            )
        ic_substeps.append(
            make_step(
                "calculus.ode.ivp.solve_system_step",
                "rules.calculus.ode.ivp.solve_system_step",
                {
                    "constants": ", \\; ".join(
                        f"{fmt_sp(c)} = {fmt_sp(subs_map[c])}" for c in c_syms
                    )
                },
                f"{fmt_sp(eq1.lhs)} = {fmt_sp(eq1.rhs)}; \\; {fmt_sp(eq2.lhs)} = {fmt_sp(eq2.rhs)}",
                ", \\; ".join(f"{fmt_sp(c)} = {fmt_sp(subs_map[c])}" for c in c_syms),
                elim_line,
                granularity_min="detailed",
                verification=passed_symbolic(),
            )
        )
    elif len(c_syms) == 1 and ic_eqs:
        c1 = c_syms[0]
        eq1 = ic_eqs[0]
        c_line = f"{fmt_sp(c1)} = {fmt_sp(subs_map[c1])}"
        ic_substeps.append(
            make_step(
                "calculus.ode.ivp.solve_system_step",
                "rules.calculus.ode.ivp.solve_system_step",
                {"constants": c_line},
                f"{fmt_sp(eq1.lhs)} = {fmt_sp(eq1.rhs)}",
                c_line,
                f"{fmt_sp(eq1.lhs)} = {fmt_sp(eq1.rhs)} \\implies {c_line}",
                granularity_min="detailed",
                verification=passed_symbolic(),
            )
        )

    particular_raw = sol_expr.subs(subs_map)
    particular_exp = sp.expand(particular_raw)
    particular = (
        particular_exp if isinstance(particular_exp, sp.Add) else sp.simplify(particular_raw)
    )
    ver = verify_ode_solution(ode.residual_func, particular, x, ode.dep_func, ics)
    if ver.status != "passed":
        return None

    consts_latex = ", \\; ".join(f"{fmt_sp(c)} = {fmt_sp(subs_map[c])}" for c in c_syms)
    ic_summary = "; \\; ".join(
        f"{ode.dep_name}{"'" * ic.order}({fmt_sp(ic.x0)}) = {fmt_sp(ic.y0)}" for ic in ics
    )
    extra_steps.append(
        make_step(
            "calculus.ode.ivp.solve_constants",
            "rules.calculus.ode.ivp.solve_constants",
            {"ics": ic_summary, "constants": consts_latex},
            ic_summary,
            consts_latex,
            consts_latex,
            substeps=tuple(ic_substeps),
            verification=passed_symbolic(),
        )
    )
    extra_steps.append(
        make_step(
            "calculus.ode.ivp.particular_solution",
            "rules.calculus.ode.ivp.particular_solution",
            {"dep": ode.dep_name, "indep": ode.indep_name, "sol": fmt_sp(particular)},
            f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(sol_expr)}",
            f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(particular)}",
            f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(particular)}",
            verification=ver,
        )
    )

    return OdeSolutionPayload(
        expr=particular,
        implicit=False,
        steps=general.steps + tuple(extra_steps),
        result_node=build_ode_result_node(ode.dep_name, ode.indep_name, particular),
        domain_conditions=general.domain_conditions,
    )


class OdeIvpRule(BaseRule):
    """Solve Cauchy Initial Value Problems (ODE + initial conditions) step by step."""

    rule_id = "calculus.ode.ivp"
    domain = "ode"
    rule_category = "ode"
    phase = "evaluate"
    priority = 96
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        parsed = parse_ivp_system(node, ctx)
        if parsed is None:
            return False
        ode, ics = parsed
        return _solve_ivp(ode, ics) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        parsed = parse_ivp_system(node, ctx)
        assert parsed is not None
        ode, ics = parsed
        payload = _solve_ivp(ode, ics)
        assert payload is not None
        return RuleApplication(
            after=payload.result_node,
            explanation_key="rules.calculus.ode.ivp.particular_solution",
            explanation_params={"dep": ode.dep_name, "indep": ode.indep_name, "sol": ""},
            equation_line_latex=payload.steps[-1].equation_line_latex,
            domain_conditions_added=payload.domain_conditions,
            steps_override=payload.steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (after,)
        parsed = parse_ivp_system(before, ctx)
        if parsed is None:
            return passed_ode()
        ode, ics = parsed
        payload = _solve_ivp(ode, ics)
        if payload is None:
            return VerificationResult(
                method="ode_substitution",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_ode_solution(
            ode.residual_func, payload.expr, ode.indep_var, ode.dep_func, ics
        )
