"""Step-by-step spherical coordinate triple integral rule (Decision 1A: iso_physics / math_us)."""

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


def _unwrap_spherical(
    node: ExprNode, ctx: RuleContext
) -> tuple[Any, Any, Any, Any, Any, Any, Any] | None:
    if not isinstance(node, FuncCallNode) or node.name not in ("sphericalint", "sphint"):
        return None
    if len(node.args) == 2:
        f_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        r_hi = ast_to_sympy(node.args[1], ctx.assumptions, ctx.conventions)
        if f_sp is None or r_hi is None:
            return None
        return (f_sp, sp.Integer(0), r_hi, sp.Integer(0), sp.pi, sp.Integer(0), 2 * sp.pi)
    if len(node.args) == 3:
        f_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        r_lo = ast_to_sympy(node.args[1], ctx.assumptions, ctx.conventions)
        r_hi = ast_to_sympy(node.args[2], ctx.assumptions, ctx.conventions)
        if any(v is None for v in (f_sp, r_lo, r_hi)):
            return None
        return (f_sp, r_lo, r_hi, sp.Integer(0), sp.pi, sp.Integer(0), 2 * sp.pi)
    if len(node.args) == 7:
        vals = [ast_to_sympy(a, ctx.assumptions, ctx.conventions) for a in node.args]
        if any(v is None for v in vals):
            return None
        # Args: (f, r_lo, r_hi, polar_lo, polar_hi, azim_lo, azim_hi)
        return (vals[0], vals[1], vals[2], vals[3], vals[4], vals[5], vals[6])
    return None


def _build_spherical_setup(
    convention: str,
) -> tuple[sp.Symbol, sp.Symbol, sp.Symbol, Any, str, str, str, str]:
    """Return (rad_sym, polar_sym, azim_sym, jacobian, transform_eq, jac_eq, tr_id, jac_id)."""
    if convention == "math_us":
        rho = sp.Symbol("\\rho", positive=True)
        phi = sp.Symbol("\\phi", real=True)  # polar [0, pi]
        theta = sp.Symbol("\\theta", real=True)  # azimuthal [0, 2pi]
        jac = rho**2 * sp.sin(phi)
        transform_eq = (
            "x = \\rho\\sin\\phi\\cos\\theta, \\; "
            "y = \\rho\\sin\\phi\\sin\\theta, \\; "
            "z = \\rho\\cos\\phi"
        )
        jac_eq = (
            "J = \\left|\\frac{\\partial(x,y,z)}{\\partial(\\rho,\\phi,\\theta)}\\right| "
            "= \\rho^2\\sin\\phi"
        )
        return (
            rho,
            phi,
            theta,
            jac,
            transform_eq,
            jac_eq,
            "multivar.integral.spherical.transform_math_us",
            "multivar.integral.spherical.jacobian_math_us",
        )
    # Default iso_physics (Decision 1A)
    r = sp.Symbol("r", positive=True)
    theta = sp.Symbol("\\theta", real=True)  # polar [0, pi]
    phi = sp.Symbol("\\phi", real=True)  # azimuthal [0, 2pi]
    jac = r**2 * sp.sin(theta)
    transform_eq = (
        "x = r\\sin\\theta\\cos\\phi, \\; y = r\\sin\\theta\\sin\\phi, \\; z = r\\cos\\theta"
    )
    jac_eq = (
        "J = \\left|\\frac{\\partial(x,y,z)}{\\partial(r,\\theta,\\phi)}\\right| = r^2\\sin\\theta"
    )
    return (
        r,
        theta,
        phi,
        jac,
        transform_eq,
        jac_eq,
        "multivar.integral.spherical.transform_iso",
        "multivar.integral.spherical.jacobian_iso",
    )


class SphericalIntegralRule(BaseRule):
    """Transform triple integral to spherical coordinates respecting iso_physics / math_us."""

    rule_id = "multivar.integral.spherical"
    domain = "multivar"
    rule_category = "multivar_integrals"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return _unwrap_spherical(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_spherical(node, ctx)
        assert spec is not None
        f_raw, r_lo_r, r_hi_r, p_lo_r, p_hi_r, a_lo_r, a_hi_r = spec

        x, y, z = sp.Symbol("x", real=True), sp.Symbol("y", real=True), sp.Symbol("z", real=True)
        rad, polar, azim, jac, tr_eq, jac_eq, tr_id, jac_id = _build_spherical_setup(
            ctx.conventions.spherical
        )
        f_xyz, r_lo, r_hi, p_lo, p_hi, a_lo, a_hi = unify_symbols_real(
            [f_raw, r_lo_r, r_hi_r, p_lo_r, p_hi_r, a_lo_r, a_hi_r],
            [x, y, z, rad, polar, azim],
        )
        pos_map = ensure_positive_params(
            [f_xyz, r_lo, r_hi, p_lo, p_hi, a_lo, a_hi],
            {"x", "y", "z", rad.name, polar.name, azim.name},
        )
        f_xyz = f_xyz.subs(pos_map)
        r_lo, r_hi = r_lo.subs(pos_map), r_hi.subs(pos_map)
        p_lo, p_hi = p_lo.subs(pos_map), p_hi.subs(pos_map)
        a_lo, a_hi = a_lo.subs(pos_map), a_hi.subs(pos_map)

        sub_map = {
            x: rad * sp.sin(polar) * sp.cos(azim),
            y: rad * sp.sin(polar) * sp.sin(azim),
            z: rad * sp.cos(polar),
        }
        f_sph = sp.trigsimp(sp.simplify(f_xyz.subs(sub_map)))
        integrand_sph = sp.trigsimp(sp.simplify(f_sph * jac))
        bounds = [(azim, a_lo, a_hi), (polar, p_lo, p_hi), (rad, r_lo, r_hi)]
        rewritten_lx = format_integral_chain_latex(integrand_sph, bounds)

        steps: list[SubstepDraft] = [
            make_mv_int_step(
                tr_id,
                f"rules.{tr_id}",
                {},
                f"f(x, y, z) = {fmt_sp(f_xyz)}",
                fmt_sp(f_sph),
                tr_eq,
            ),
            make_mv_int_step(
                jac_id,
                f"rules.{jac_id}",
                {"jacobian": fmt_sp(jac)},
                "dx \\, dy \\, dz",
                f"{fmt_sp(jac)} \\, d{rad.name} \\, d{polar.name} \\, d{azim.name}",
                jac_eq,
            ),
            make_mv_int_step(
                "multivar.integral.spherical.rewrite",
                "rules.multivar.integral.spherical.rewrite",
                {
                    "convention": ctx.conventions.spherical,
                    "r_lo": fmt_sp(r_lo),
                    "r_hi": fmt_sp(r_hi),
                    "p_lo": fmt_sp(p_lo),
                    "p_hi": fmt_sp(p_hi),
                    "a_lo": fmt_sp(a_lo),
                    "a_hi": fmt_sp(a_hi),
                },
                f"\\iiint_V \\left({fmt_sp(f_xyz)}\\right) \\, dV",
                rewritten_lx,
                rewritten_lx,
            ),
        ]

        v1, s1 = integrate_layer_steps(
            integrand_sph, rad, r_lo, r_hi, held_vars=[polar.name, azim.name], layer_label="inner"
        )
        steps.append(s1)
        v2, s2 = integrate_layer_steps(
            v1, polar, p_lo, p_hi, held_vars=[azim.name], layer_label="middle"
        )
        steps.append(s2)
        final_val, s3 = integrate_layer_steps(
            v2, azim, a_lo, a_hi, held_vars=[], layer_label="outer"
        )
        steps.append(s3)

        ver = verify_iterated_integral(integrand_sph, bounds, final_val)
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
        spec = _unwrap_spherical(before, ctx)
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
        f_raw, r_lo_r, r_hi_r, p_lo_r, p_hi_r, a_lo_r, a_hi_r = spec
        x, y, z = sp.Symbol("x", real=True), sp.Symbol("y", real=True), sp.Symbol("z", real=True)
        rad, polar, azim, jac, *_ = _build_spherical_setup(ctx.conventions.spherical)
        f_xyz, r_lo, r_hi, p_lo, p_hi, a_lo, a_hi = unify_symbols_real(
            [f_raw, r_lo_r, r_hi_r, p_lo_r, p_hi_r, a_lo_r, a_hi_r],
            [x, y, z, rad, polar, azim],
        )
        sub_map = {
            x: rad * sp.sin(polar) * sp.cos(azim),
            y: rad * sp.sin(polar) * sp.sin(azim),
            z: rad * sp.cos(polar),
        }
        integrand_sph = sp.trigsimp(f_xyz.subs(sub_map)) * jac
        return verify_iterated_integral(
            integrand_sph, [(azim, a_lo, a_hi), (polar, p_lo, p_hi), (rad, r_lo, r_hi)], cand
        )
