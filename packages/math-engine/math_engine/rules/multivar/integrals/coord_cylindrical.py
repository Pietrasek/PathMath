"""Step-by-step cylindrical coordinate triple integral transformation (J = r)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.multivar._helpers import fmt_sp
from math_engine.rules.multivar.integrals._helpers import (
    ensure_positive_params,
    format_integral_chain_latex,
    integrate_layer_steps,
    make_mv_int_step,
    passed_mv_int,
    sp_to_safe_ast,
    unify_symbols_real,
)
from math_engine.verifier.multivar_integral_verifier import verify_iterated_integral
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _unwrap_cylindrical(
    node: ExprNode, ctx: RuleContext
) -> tuple[Any, Any, Any, Any, Any, Any, Any] | None:
    if not isinstance(node, FuncCallNode) or node.name not in ("cylindricalint", "cylint"):
        return None
    if len(node.args) == 3:
        f_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        r_hi = ast_to_sympy(node.args[1], ctx.assumptions, ctx.conventions)
        z_hi = ast_to_sympy(node.args[2], ctx.assumptions, ctx.conventions)
        if any(v is None for v in (f_sp, r_hi, z_hi)):
            return None
        return (f_sp, sp.Integer(0), r_hi, sp.Integer(0), 2 * sp.pi, sp.Integer(0), z_hi)
    if len(node.args) == 7:
        vals = [ast_to_sympy(a, ctx.assumptions, ctx.conventions) for a in node.args]
        if any(v is None for v in vals):
            return None
        return (vals[0], vals[1], vals[2], vals[3], vals[4], vals[5], vals[6])
    return None


class CylindricalIntegralRule(BaseRule):
    """Transform triple integral to cylindrical coordinates (r, theta, z) with Jacobian J = r."""

    rule_id = "multivar.integral.cylindrical"
    domain = "multivar"
    rule_category = "multivar_integrals"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return _unwrap_cylindrical(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_cylindrical(node, ctx)
        assert spec is not None
        f_raw, r_lo_r, r_hi_r, th_lo_r, th_hi_r, z_lo_r, z_hi_r = spec

        x = sp.Symbol("x", real=True)
        y = sp.Symbol("y", real=True)
        z = sp.Symbol("z", real=True)
        r = sp.Symbol("r", positive=True)
        theta = sp.Symbol("\\theta", real=True)

        f_xyz, r_lo, r_hi, th_lo, th_hi, z_lo, z_hi = unify_symbols_real(
            [f_raw, r_lo_r, r_hi_r, th_lo_r, th_hi_r, z_lo_r, z_hi_r],
            [x, y, z, r, theta],
        )
        pos_map = ensure_positive_params(
            [f_xyz, r_lo, r_hi, th_lo, th_hi, z_lo, z_hi], {"x", "y", "z", "r", "\\theta"}
        )
        f_xyz = f_xyz.subs(pos_map)
        r_lo, r_hi = r_lo.subs(pos_map), r_hi.subs(pos_map)
        th_lo, th_hi = th_lo.subs(pos_map), th_hi.subs(pos_map)
        z_lo, z_hi = z_lo.subs(pos_map), z_hi.subs(pos_map)

        sub_map = {x: r * sp.cos(theta), y: r * sp.sin(theta)}
        f_cyl = sp.trigsimp(sp.simplify(f_xyz.subs(sub_map)))
        z_lo_c = sp.trigsimp(sp.simplify(z_lo.subs(sub_map)))
        z_hi_c = sp.trigsimp(sp.simplify(z_hi.subs(sub_map)))
        integrand_cyl = sp.trigsimp(sp.simplify(f_cyl * r))

        bounds = [(theta, th_lo, th_hi), (r, r_lo, r_hi), (z, z_lo_c, z_hi_c)]
        rewritten_lx = format_integral_chain_latex(integrand_cyl, bounds)
        jac_lx = (
            "\\begin{vmatrix} "
            "\\cos\\theta & -r\\sin\\theta & 0 \\\\ "
            "\\sin\\theta & r\\cos\\theta & 0 \\\\ "
            "0 & 0 & 1 "
            "\\end{vmatrix} = r"
        )

        steps: list[SubstepDraft] = [
            make_mv_int_step(
                "multivar.integral.cylindrical.transform",
                "rules.multivar.integral.cylindrical.transform",
                {},
                f"f(x, y, z) = {fmt_sp(f_xyz)}",
                f"f(r\\cos\\theta, r\\sin\\theta, z) = {fmt_sp(f_cyl)}",
                "x = r\\cos\\theta, \\; y = r\\sin\\theta, \\; z = z",
            ),
            make_mv_int_step(
                "multivar.integral.cylindrical.jacobian",
                "rules.multivar.integral.cylindrical.jacobian",
                {"jacobian": "r"},
                "dx \\, dy \\, dz",
                "r \\, dz \\, dr \\, d\\theta",
                f"J = {jac_lx}",
            ),
            make_mv_int_step(
                "multivar.integral.cylindrical.rewrite",
                "rules.multivar.integral.cylindrical.rewrite",
                {
                    "r_lo": fmt_sp(r_lo),
                    "r_hi": fmt_sp(r_hi),
                    "th_lo": fmt_sp(th_lo),
                    "th_hi": fmt_sp(th_hi),
                    "z_lo": fmt_sp(z_lo_c),
                    "z_hi": fmt_sp(z_hi_c),
                },
                f"\\iiint_V \\left({fmt_sp(f_xyz)}\\right) \\, dV",
                rewritten_lx,
                rewritten_lx,
            ),
        ]

        v1, s1 = integrate_layer_steps(
            integrand_cyl, z, z_lo_c, z_hi_c, held_vars=["r", "\\theta"], layer_label="inner"
        )
        steps.append(s1)
        v2, s2 = integrate_layer_steps(
            v1, r, r_lo, r_hi, held_vars=["\\theta"], layer_label="middle"
        )
        steps.append(s2)
        final_val, s3 = integrate_layer_steps(
            v2, theta, th_lo, th_hi, held_vars=[], layer_label="outer"
        )
        steps.append(s3)

        ver = verify_iterated_integral(integrand_cyl, bounds, final_val)
        steps.append(
            make_mv_int_step(
                "multivar.integral.result",
                "rules.multivar.integral.result",
                {"val": fmt_sp(final_val)},
                rewritten_lx,
                fmt_sp(final_val),
                f"{rewritten_lx} = {fmt_sp(final_val)}",
                verification=ver,
            )
        )

        return RuleApplication(
            after=sp_to_safe_ast(final_val),
            explanation_key="rules.multivar.integral.result",
            explanation_params={"val": fmt_sp(final_val)},
            equation_line_latex=f"{rewritten_lx} = {fmt_sp(final_val)}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _unwrap_cylindrical(before, ctx)
        if spec is None:
            return passed_mv_int()
        cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if cand is None:
            return VerificationResult(
                method="multivar_integral_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        f_raw, r_lo_r, r_hi_r, th_lo_r, th_hi_r, z_lo_r, z_hi_r = spec
        x, y, z = sp.Symbol("x", real=True), sp.Symbol("y", real=True), sp.Symbol("z", real=True)
        r, theta = sp.Symbol("r", positive=True), sp.Symbol("\\theta", real=True)
        f_xyz, r_lo, r_hi, th_lo, th_hi, z_lo, z_hi = unify_symbols_real(
            [f_raw, r_lo_r, r_hi_r, th_lo_r, th_hi_r, z_lo_r, z_hi_r], [x, y, z, r, theta]
        )
        sub_map = {x: r * sp.cos(theta), y: r * sp.sin(theta)}
        return verify_iterated_integral(
            sp.trigsimp(f_xyz.subs(sub_map)) * r,
            [
                (theta, th_lo, th_hi),
                (r, r_lo, r_hi),
                (z, sp.trigsimp(z_lo.subs(sub_map)), sp.trigsimp(z_hi.subs(sub_map))),
            ],
            cand,
        )
