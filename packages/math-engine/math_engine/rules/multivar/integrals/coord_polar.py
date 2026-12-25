"""Step-by-step polar coordinate double integral transformation (J = r)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, IntegralNode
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


def _detect_disk_radius(
    outer: IntegralNode, inner: IntegralNode, ctx: RuleContext
) -> tuple[Any, Any, Any, Any, Any] | None:
    """Detect Cartesian integral over full/half/quarter disk."""
    if (
        outer.variable != "x"
        or inner.variable != "y"
        or outer.lower is None
        or outer.upper is None
        or inner.lower is None
        or inner.upper is None
    ):
        return None
    x = sp.Symbol("x", real=True)
    y = sp.Symbol("y", real=True)
    ig_r = ast_to_sympy(inner.integrand, ctx.assumptions, ctx.conventions)
    in_lo_r = ast_to_sympy(inner.lower, ctx.assumptions, ctx.conventions)
    in_hi_r = ast_to_sympy(inner.upper, ctx.assumptions, ctx.conventions)
    out_lo_r = ast_to_sympy(outer.lower, ctx.assumptions, ctx.conventions)
    out_hi_r = ast_to_sympy(outer.upper, ctx.assumptions, ctx.conventions)
    if any(v is None for v in (ig_r, in_lo_r, in_hi_r, out_lo_r, out_hi_r)):
        return None
    ig, in_lo, in_hi, out_lo, out_hi = unify_symbols_real(
        [ig_r, in_lo_r, in_hi_r, out_lo_r, out_hi_r], [x, y]
    )
    pos_map = ensure_positive_params([ig, in_lo, in_hi, out_lo, out_hi], {"x", "y"})
    R_cand = sp.simplify(out_hi.subs(pos_map))
    if R_cand == 0 or (isinstance(R_cand, sp.Basic) and x in R_cand.free_symbols):
        return None
    sqrt_target = sp.sqrt(R_cand**2 - x**2)
    hi_match = sp.simplify(in_hi.subs(pos_map) - sqrt_target) == 0
    if not hi_match:
        return None
    is_full_disk = (
        sp.simplify(out_lo.subs(pos_map) + R_cand) == 0
        and sp.simplify(in_lo.subs(pos_map) + sqrt_target) == 0
    )
    is_upper_half = sp.simplify(out_lo.subs(pos_map) + R_cand) == 0 and sp.simplify(in_lo) == 0
    is_quarter = sp.simplify(out_lo) == 0 and sp.simplify(in_lo) == 0
    if is_full_disk:
        return (ig.subs(pos_map), sp.Integer(0), R_cand, sp.Integer(0), 2 * sp.pi)
    if is_upper_half:
        return (ig.subs(pos_map), sp.Integer(0), R_cand, sp.Integer(0), sp.pi)
    if is_quarter:
        return (ig.subs(pos_map), sp.Integer(0), R_cand, sp.Integer(0), sp.pi / 2)
    return None


def _unwrap_polar(node: ExprNode, ctx: RuleContext) -> tuple[Any, Any, Any, Any, Any] | None:
    if isinstance(node, FuncCallNode) and node.name in ("polarint", "iintpolar"):
        if len(node.args) == 2:
            f_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
            r_hi = ast_to_sympy(node.args[1], ctx.assumptions, ctx.conventions)
            if f_sp is None or r_hi is None:
                return None
            return (f_sp, sp.Integer(0), r_hi, sp.Integer(0), 2 * sp.pi)
        if len(node.args) == 5:
            vals = [ast_to_sympy(a, ctx.assumptions, ctx.conventions) for a in node.args]
            if any(v is None for v in vals):
                return None
            return (vals[0], vals[1], vals[2], vals[3], vals[4])
    if (
        isinstance(node, IntegralNode)
        and isinstance(node.integrand, IntegralNode)
        and not isinstance(node.integrand.integrand, IntegralNode)
    ):
        return _detect_disk_radius(node, node.integrand, ctx)
    return None


class PolarIntegralRule(BaseRule):
    """Transform double integral to polar coordinates (r, theta) with Jacobian J = r."""

    rule_id = "multivar.integral.polar"
    domain = "multivar"
    rule_category = "multivar_integrals"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return _unwrap_polar(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_polar(node, ctx)
        assert spec is not None
        f_raw, r_lo_raw, r_hi_raw, th_lo_raw, th_hi_raw = spec

        x = sp.Symbol("x", real=True)
        y = sp.Symbol("y", real=True)
        r = sp.Symbol("r", positive=True)
        theta = sp.Symbol("\\theta", real=True)
        f_xy, r_lo, r_hi, th_lo, th_hi = unify_symbols_real(
            [f_raw, r_lo_raw, r_hi_raw, th_lo_raw, th_hi_raw], [x, y, r, theta]
        )
        pos_map = ensure_positive_params(
            [f_xy, r_lo, r_hi, th_lo, th_hi], {"x", "y", "r", "\\theta"}
        )
        f_xy = f_xy.subs(pos_map)
        r_lo = r_lo.subs(pos_map)
        r_hi = r_hi.subs(pos_map)
        th_lo = th_lo.subs(pos_map)
        th_hi = th_hi.subs(pos_map)

        sub_map = {x: r * sp.cos(theta), y: r * sp.sin(theta)}
        f_polar = sp.trigsimp(sp.simplify(f_xy.subs(sub_map)))
        integrand_polar = sp.trigsimp(sp.simplify(f_polar * r))
        bounds = [(theta, th_lo, th_hi), (r, r_lo, r_hi)]
        rewritten_lx = format_integral_chain_latex(integrand_polar, bounds)

        jac_mat_lx = (
            "\\begin{vmatrix} "
            "\\cos\\theta & -r\\sin\\theta \\\\ "
            "\\sin\\theta & r\\cos\\theta "
            "\\end{vmatrix} = r(\\cos^2\\theta + \\sin^2\\theta) = r"
        )
        steps: list[SubstepDraft] = [
            make_mv_int_step(
                "multivar.integral.polar.transform",
                "rules.multivar.integral.polar.transform",
                {},
                f"f(x, y) = {fmt_sp(f_xy)}",
                f"f(r\\cos\\theta, r\\sin\\theta) = {fmt_sp(f_polar)}",
                "x = r\\cos\\theta, \\; y = r\\sin\\theta, \\; x^2 + y^2 = r^2",
            ),
            make_mv_int_step(
                "multivar.integral.polar.jacobian",
                "rules.multivar.integral.polar.jacobian",
                {"jacobian": "r"},
                "dx \\, dy",
                "r \\, dr \\, d\\theta",
                f"J = {jac_mat_lx}",
            ),
            make_mv_int_step(
                "multivar.integral.polar.rewrite",
                "rules.multivar.integral.polar.rewrite",
                {
                    "r_lo": fmt_sp(r_lo),
                    "r_hi": fmt_sp(r_hi),
                    "th_lo": fmt_sp(th_lo),
                    "th_hi": fmt_sp(th_hi),
                },
                f"\\iint_D \\left({fmt_sp(f_xy)}\\right) \\, dA",
                rewritten_lx,
                rewritten_lx,
            ),
        ]

        v1, s1 = integrate_layer_steps(
            integrand_polar, r, r_lo, r_hi, held_vars=["\\theta"], layer_label="inner"
        )
        steps.append(s1)
        final_val, s2 = integrate_layer_steps(
            v1, theta, th_lo, th_hi, held_vars=[], layer_label="outer"
        )
        steps.append(s2)

        ver = verify_iterated_integral(integrand_polar, bounds, final_val)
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
        spec = _unwrap_polar(before, ctx)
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
        f_raw, r_lo_raw, r_hi_raw, th_lo_raw, th_hi_raw = spec
        x = sp.Symbol("x", real=True)
        y = sp.Symbol("y", real=True)
        r = sp.Symbol("r", positive=True)
        theta = sp.Symbol("\\theta", real=True)
        f_xy, r_lo, r_hi, th_lo, th_hi = unify_symbols_real(
            [f_raw, r_lo_raw, r_hi_raw, th_lo_raw, th_hi_raw], [x, y, r, theta]
        )
        f_polar = sp.trigsimp(f_xy.subs({x: r * sp.cos(theta), y: r * sp.sin(theta)}))
        return verify_iterated_integral(f_polar * r, [(theta, th_lo, th_hi), (r, r_lo, r_hi)], cand)
