"""Solve linear constant-coefficient ODEs with initial conditions via Laplace transform."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    DerivativeNode,
    EquationNode,
    ExprNode,
    FuncCallNode,
    SymbolNode,
    SystemNode,
)
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.transforms._helpers import (
    fmt_sp,
    make_transform_step,
    passed_transform,
    sp_to_ast_safe,
)
from math_engine.rules.transforms.laplace import _eval_laplace_core
from math_engine.rules.transforms.laplace_inverse import invert_laplace_with_steps
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from math_engine.verifier.transforms_verifier import verify_laplace_ode
from shared_schemas import VerificationResult


def _parse_laplace_ode_system(
    node: SystemNode, ctx: RuleContext
) -> tuple[sp.Eq, list[tuple[int, Any]], sp.Symbol, sp.Symbol] | None:
    if len(node.equations) < 2:
        return None
    ode_eq = node.equations[0]
    lhs_sp = ast_to_sympy(ode_eq.lhs, ctx.assumptions, ctx.conventions)
    rhs_sp = ast_to_sympy(ode_eq.rhs, ctx.assumptions, ctx.conventions)
    if lhs_sp is None or rhs_sp is None:
        return None
    derivs = sorted(lhs_sp.atoms(sp.Derivative), key=str)
    if not derivs:
        return None
    d0 = derivs[0]
    if not isinstance(d0.expr, sp.Symbol) or len(set(d0.variables)) != 1:
        return None
    y_sym = d0.expr
    # Detect independent variable from prime_deriv (default 'x') or explicit t
    indep_sym = d0.variables[0]
    if any(
        isinstance(eq.lhs, FuncCallNode) and eq.lhs.args and isinstance(eq.lhs.args[0], SymbolNode)
        for eq in node.equations[1:]
    ):
        pass
    # Keep indep_sym consistent with ODE derivatives; unify if rhs has 't'
    if sp.Symbol("t") in rhs_sp.free_symbols and indep_sym.name == "x":
        t_sym = sp.Symbol("t")
        lhs_sp = lhs_sp.subs(indep_sym, t_sym)
        indep_sym = t_sym

    ics: list[tuple[int, Any]] = []
    for eq in node.equations[1:]:
        val_sp = ast_to_sympy(eq.rhs, ctx.assumptions, ctx.conventions)
        if val_sp is None:
            return None
        if isinstance(eq.lhs, DerivativeNode):
            ics.append((eq.lhs.order, val_sp))
        elif isinstance(eq.lhs, FuncCallNode) and eq.lhs.name.rstrip("'") == y_sym.name:
            order = len(eq.lhs.name) - len(eq.lhs.name.rstrip("'"))
            ics.append((order, val_sp))
        else:
            return None
    return sp.Eq(lhs_sp, rhs_sp), ics, y_sym, indep_sym


class LaplaceOdeRule(BaseRule):
    """Solve linear ODE IVP via Laplace transform -> algebraic Y(s) -> inverse Laplace."""

    rule_id = "transforms.laplace_ode"
    domain = "transforms"
    rule_category = "transform"
    phase = "evaluate"
    priority = 99
    granularity_min = "standard"

    def _compute(
        self, node: SystemNode, ctx: RuleContext
    ) -> tuple[EquationNode, list[SubstepDraft]] | None:
        parsed = _parse_laplace_ode_system(node, ctx)
        if parsed is None:
            return None
        ode_eq, ics, y_sym, t_sym = parsed
        s_sym = sp.Symbol("s")
        Y_s = sp.Symbol("Y")

        d2 = sp.Derivative(y_sym, (t_sym, 2))
        d1 = sp.Derivative(y_sym, t_sym)
        lhs_exp = sp.expand(ode_eq.lhs)
        c2 = sp.simplify(lhs_exp.coeff(d2))
        c1 = sp.simplify(lhs_exp.coeff(d1))
        c0 = sp.simplify(lhs_exp.subs({d2: 0, d1: 0}).coeff(y_sym))
        if t_sym in c2.free_symbols or t_sym in c1.free_symbols or t_sym in c0.free_symbols:
            return None

        ic_map = {order: val for order, val in ics}
        y0 = ic_map.get(0, sp.Integer(0))
        yp0 = ic_map.get(1, sp.Integer(0))

        # Transform RHS
        if ode_eq.rhs == 0:
            rhs_s: Any = sp.Integer(0)
        else:
            r_res, _, _ = _eval_laplace_core(ode_eq.rhs, t_sym, s_sym)
            if r_res is None:
                return None
            rhs_s = r_res

        # Build algebraic equation in s
        s_lhs_sym = (
            c2 * (s_sym**2 * Y_s - s_sym * sp.Symbol("y(0)") - sp.Symbol("y'(0)"))
            + c1 * (s_sym * Y_s - sp.Symbol("y(0)"))
            + c0 * Y_s
        )
        s_lhs_ic = c2 * (s_sym**2 * Y_s - s_sym * y0 - yp0) + c1 * (s_sym * Y_s - y0) + c0 * Y_s

        char_poly = c2 * s_sym**2 + c1 * s_sym + c0
        if char_poly == 0:
            return None
        ic_rhs = sp.simplify(rhs_s + c2 * (s_sym * y0 + yp0) + c1 * y0)
        Y_sol = sp.simplify(ic_rhs / char_poly)

        sol_t, inv_steps = invert_laplace_with_steps(Y_sol, s_sym, t_sym)
        if sol_t is None:
            return None

        ver = verify_laplace_ode(ode_eq, ics, y_sym, t_sym, sol_t)
        steps: list[SubstepDraft] = [
            make_transform_step(
                "transforms.laplace_ode.take_laplace",
                "rules.transforms.laplace_ode.take_laplace",
                {},
                to_latex(node.equations[0]),
                f"{fmt_sp(s_lhs_sym)} = {fmt_sp(rhs_s)}",
                f"{fmt_sp(s_lhs_sym)} = {fmt_sp(rhs_s)}",
            ),
            make_transform_step(
                "transforms.laplace_ode.substitute_ics",
                "rules.transforms.laplace_ode.substitute_ics",
                {"y0": fmt_sp(y0), "yp0": fmt_sp(yp0)},
                f"{fmt_sp(s_lhs_sym)} = {fmt_sp(rhs_s)}",
                f"{fmt_sp(s_lhs_ic)} = {fmt_sp(rhs_s)}",
                f"{fmt_sp(s_lhs_ic)} = {fmt_sp(rhs_s)}",
            ),
            make_transform_step(
                "transforms.laplace_ode.solve_for_Y",
                "rules.transforms.laplace_ode.solve_for_Y",
                {},
                f"{fmt_sp(s_lhs_ic)} = {fmt_sp(rhs_s)}",
                f"Y(s) = {fmt_sp(Y_sol)}",
                f"Y(s) = {fmt_sp(Y_sol)}",
            ),
            *inv_steps,
            make_transform_step(
                "transforms.laplace_ode.final_solution",
                "rules.transforms.laplace_ode.final_solution",
                {"var": t_sym.name},
                f"Y(s) = {fmt_sp(Y_sol)}",
                f"{y_sym.name}({t_sym.name}) = {fmt_sp(sol_t)}",
                f"{y_sym.name}({t_sym.name}) = {fmt_sp(sol_t)}",
                verification=ver,
            ),
        ]
        sol_eq = EquationNode(
            lhs=FuncCallNode(y_sym.name, (SymbolNode(t_sym.name),)),
            rhs=sp_to_ast_safe(sp.expand(sol_t), simplify_expr=False),
        )
        return sol_eq, steps

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            isinstance(node, SystemNode)
            and (ctx.module == "transforms" or ctx.operation == "laplace_ode")
            and self._compute(node, ctx) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, SystemNode)
        computed = self._compute(node, ctx)
        assert computed is not None
        sol_eq, steps = computed
        return RuleApplication(
            after=sol_eq,
            explanation_key=steps[-1].explanation_key,
            explanation_params=steps[-1].explanation_params,
            equation_line_latex=steps[-1].equation_line_latex,
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        if not isinstance(before, SystemNode) or not isinstance(after, EquationNode):
            return passed_transform()
        parsed = _parse_laplace_ode_system(before, ctx)
        cand = ast_to_sympy(after.rhs, ctx.assumptions, ctx.conventions)
        if parsed is None or cand is None:
            return passed_transform()
        ode_eq, ics, y_sym, t_sym = parsed
        return verify_laplace_ode(ode_eq, ics, y_sym, t_sym, cand)
