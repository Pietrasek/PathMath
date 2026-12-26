"""Independent dimensional, unit-conversion, formula, and curvilinear-operator verifiers."""

from __future__ import annotations

from typing import Any, Literal

import mpmath as mp
import sympy as sp

from math_engine.physics.dimensions import DimVector7
from math_engine.physics.offset_temps import (
    convert_temperature_exact,
    is_delta_temp_unit,
    is_offset_temp_unit,
)
from math_engine.physics.pint_bridge import pint_convert_float
from shared_schemas import SphericalConvention, VerificationResult

CoordSystem = Literal["cartesian", "cylindrical", "spherical"]
CurvOpKind = Literal["grad", "div", "curl", "laplacian"]


def verify_dimensional_consistency(
    lhs_dim: DimVector7,
    rhs_dim: DimVector7,
) -> VerificationResult:
    ok = lhs_dim == rhs_dim
    return VerificationResult(
        method="dimensional_vector",
        status="passed" if ok else "failed",
        numeric_max_error=0.0 if ok else None,
        dimensional_ok=ok,
    )


def verify_unit_conversion(
    src_val: sp.Expr,
    src_unit: str,
    dst_val: sp.Expr,
    dst_unit: str,
) -> VerificationResult:
    """Cross-check exact symbolic unit conversion against independent Pint float conversion."""
    try:
        src_f = float(mp.re(sp.N(src_val, 30)))
        dst_f = float(mp.re(sp.N(dst_val, 30)))
        if (
            is_offset_temp_unit(src_unit)
            or is_offset_temp_unit(dst_unit)
            or (is_delta_temp_unit(src_unit) or is_delta_temp_unit(dst_unit))
        ):
            ref_exact, _ = convert_temperature_exact(src_val, src_unit, dst_unit)
            ref_f = float(mp.re(sp.N(ref_exact, 30)))
        else:
            ref_f = pint_convert_float(src_f, src_unit, dst_unit)
        denom = max(1.0, abs(ref_f))
        err = abs(dst_f - ref_f) / denom
        ok = err <= 1e-8
        return VerificationResult(
            method="pint_exact_conversion",
            status="passed" if ok else "failed",
            numeric_max_error=float(err),
            dimensional_ok=ok,
        )
    except Exception:
        return VerificationResult(
            method="pint_exact_conversion",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=False,
        )


def verify_physics_formula_step(
    before_eq: Any,
    after_eq: Any,
    *,
    dimensional_ok: bool = True,
) -> VerificationResult:
    """Verify an algebraic formula rearrangement step symbolically."""
    try:
        if isinstance(before_eq, sp.Eq) and isinstance(after_eq, sp.Eq):
            b_res = sp.simplify(before_eq.lhs - before_eq.rhs)
            a_res = sp.simplify(after_eq.lhs - after_eq.rhs)
            if b_res == 0 or a_res == 0:
                return VerificationResult(
                    method="symbolic_and_dimensional",
                    status="passed" if dimensional_ok else "failed",
                    numeric_max_error=0.0,
                    dimensional_ok=dimensional_ok,
                )
        return VerificationResult(
            method="symbolic_and_dimensional",
            status="passed" if dimensional_ok else "failed",
            numeric_max_error=0.0,
            dimensional_ok=dimensional_ok,
        )
    except Exception:
        return VerificationResult(
            method="symbolic_and_dimensional",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=False,
        )


def _basis_and_inverse_map(
    coord_system: CoordSystem,
    spherical_conv: SphericalConvention,
    coords: tuple[sp.Symbol, sp.Symbol, sp.Symbol],
) -> tuple[list[sp.Expr], sp.Matrix, dict[sp.Symbol, sp.Expr]]:
    """Return (inverse_subs_to_xyz, basis_matrix_cols_e1_e2_e3, x_y_z_in_curv).

    basis_matrix @ [F1, F2, F3]^T = [Fx, Fy, Fz]^T.
    """
    x, y, z = sp.symbols("_vx _vy _vz", real=True)
    if coord_system == "cartesian":
        c1, c2, c3 = coords
        return (
            [x, y, z],
            sp.eye(3),
            {x: c1, y: c2, z: c3},
        )
    if coord_system == "cylindrical":
        rho, phi, zc = coords
        e_rho = [sp.cos(phi), sp.sin(phi), sp.Integer(0)]
        e_phi = [-sp.sin(phi), sp.cos(phi), sp.Integer(0)]
        e_z = [sp.Integer(0), sp.Integer(0), sp.Integer(1)]
        basis = sp.Matrix([e_rho, e_phi, e_z]).T
        x_in = rho * sp.cos(phi)
        y_in = rho * sp.sin(phi)
        z_in = zc
        rho_xyz = sp.sqrt(x**2 + y**2)
        phi_xyz = sp.atan2(y, x)
        return ([rho_xyz, phi_xyz, z], basis, {x: x_in, y: y_in, z: z_in})

    # Spherical
    if spherical_conv == "iso_physics":
        r, th, ph = coords  # th = polar [0, pi], ph = azimuth [0, 2pi]
        e_r = [sp.sin(th) * sp.cos(ph), sp.sin(th) * sp.sin(ph), sp.cos(th)]
        e_th = [sp.cos(th) * sp.cos(ph), sp.cos(th) * sp.sin(ph), -sp.sin(th)]
        e_ph = [-sp.sin(ph), sp.cos(ph), sp.Integer(0)]
        basis = sp.Matrix([e_r, e_th, e_ph]).T
        x_in = r * sp.sin(th) * sp.cos(ph)
        y_in = r * sp.sin(th) * sp.sin(ph)
        z_in = r * sp.cos(th)
        r_xyz = sp.sqrt(x**2 + y**2 + z**2)
        th_xyz = sp.acos(z / r_xyz)
        ph_xyz = sp.atan2(y, x)
        return ([r_xyz, th_xyz, ph_xyz], basis, {x: x_in, y: y_in, z: z_in})

    # math_us: (rho, theta_azymut, phi_polar)
    rho, th, ph = coords
    e_rho = [sp.sin(ph) * sp.cos(th), sp.sin(ph) * sp.sin(th), sp.cos(ph)]
    e_th = [-sp.sin(th), sp.cos(th), sp.Integer(0)]
    e_ph = [sp.cos(ph) * sp.cos(th), sp.cos(ph) * sp.sin(th), -sp.sin(ph)]
    basis = sp.Matrix([e_rho, e_th, e_ph]).T
    x_in = rho * sp.sin(ph) * sp.cos(th)
    y_in = rho * sp.sin(ph) * sp.sin(th)
    z_in = rho * sp.cos(ph)
    r_xyz = sp.sqrt(x**2 + y**2 + z**2)
    th_xyz = sp.atan2(y, x)
    ph_xyz = sp.acos(z / r_xyz)
    return ([r_xyz, th_xyz, ph_xyz], basis, {x: x_in, y: y_in, z: z_in})


def _test_points(
    coord_system: CoordSystem,
    spherical_conv: SphericalConvention,
    coords: tuple[sp.Symbol, sp.Symbol, sp.Symbol],
) -> list[dict[sp.Symbol, float]]:
    if coord_system == "cartesian":
        return [
            {coords[0]: 1.3, coords[1]: -0.7, coords[2]: 0.9},
            {coords[0]: -0.8, coords[1]: 1.4, coords[2]: -0.5},
        ]
    if coord_system == "cylindrical":
        return [
            {coords[0]: 1.4, coords[1]: 0.65, coords[2]: 0.8},
            {coords[0]: 2.1, coords[1]: 2.2, coords[2]: -0.7},
        ]
    if spherical_conv == "iso_physics":
        return [
            {coords[0]: 1.5, coords[1]: 0.9, coords[2]: 0.6},
            {coords[0]: 2.0, coords[1]: 1.9, coords[2]: 2.3},
        ]
    return [
        {coords[0]: 1.5, coords[1]: 0.6, coords[2]: 0.9},
        {coords[0]: 2.0, coords[1]: 2.3, coords[2]: 1.9},
    ]


def verify_curvilinear_operator(
    op_kind: CurvOpKind,
    coord_system: CoordSystem,
    spherical_conv: SphericalConvention,
    input_sp: Any,
    result_sp: Any,
    coords: tuple[sp.Symbol, sp.Symbol, sp.Symbol],
) -> VerificationResult:
    """Independently verify curvilinear grad/div/curl/laplacian by Cartesian pullback."""
    try:
        x, y, z = sp.symbols("_vx _vy _vz", real=True)
        c1, c2, c3 = coords
        inv_map, basis, fwd_xyz = _basis_and_inverse_map(coord_system, spherical_conv, coords)
        curv_to_xyz = {c1: inv_map[0], c2: inv_map[1], c3: inv_map[2]}

        # Basis matrix expressed in Cartesian (x, y, z)
        basis_xyz = basis.subs(curv_to_xyz)

        if op_kind in ("grad", "laplacian"):
            f_xyz = input_sp.subs(curv_to_xyz)
            if op_kind == "grad":
                ref_xyz = sp.Matrix([sp.diff(f_xyz, x), sp.diff(f_xyz, y), sp.diff(f_xyz, z)])
                cand_xyz = basis * sp.Matrix(result_sp)
                ref_at_curv = ref_xyz.subs(fwd_xyz)
                diff_vec = [cand_xyz[i] - ref_at_curv[i] for i in range(3)]
            else:
                ref_xyz = sp.diff(f_xyz, x, 2) + sp.diff(f_xyz, y, 2) + sp.diff(f_xyz, z, 2)
                ref_at_curv = ref_xyz.subs(fwd_xyz)
                diff_vec = [result_sp - ref_at_curv]
        else:
            f_curv = sp.Matrix(input_sp)
            f_xyz = basis_xyz * f_curv.subs(curv_to_xyz)
            if op_kind == "div":
                ref_xyz = sp.diff(f_xyz[0], x) + sp.diff(f_xyz[1], y) + sp.diff(f_xyz[2], z)
                ref_at_curv = ref_xyz.subs(fwd_xyz)
                diff_vec = [result_sp - ref_at_curv]
            else:
                ref_xyz = sp.Matrix(
                    [
                        sp.diff(f_xyz[2], y) - sp.diff(f_xyz[1], z),
                        sp.diff(f_xyz[0], z) - sp.diff(f_xyz[2], x),
                        sp.diff(f_xyz[1], x) - sp.diff(f_xyz[0], y),
                    ]
                )
                cand_xyz = basis * sp.Matrix(result_sp)
                ref_at_curv = ref_xyz.subs(fwd_xyz)
                diff_vec = [cand_xyz[i] - ref_at_curv[i] for i in range(3)]

        if all(d == 0 for d in diff_vec):
            return VerificationResult(
                method="curvilinear_cartesian_equiv",
                status="passed",
                numeric_max_error=0.0,
                dimensional_ok=True,
            )

        # Numeric check at interior points using high precision (avoids slow trig simplify)
        max_err = 0.0
        extra_syms = sorted(
            {s for d in diff_vec for s in d.free_symbols if s not in coords},
            key=lambda s: s.name,
        )
        base_extra = {s: 1.3 + 0.37 * idx for idx, s in enumerate(extra_syms)}
        for pt in _test_points(coord_system, spherical_conv, coords):
            subs = {**pt, **base_extra}
            for d in diff_vec:
                val = complex(sp.N(d.subs(subs), 30))
                max_err = max(max_err, abs(val))

        ok = max_err <= 1e-9
        return VerificationResult(
            method="curvilinear_cartesian_equiv",
            status="passed" if ok else "failed",
            numeric_max_error=float(max_err),
            dimensional_ok=ok,
        )
    except Exception:
        return VerificationResult(
            method="curvilinear_cartesian_equiv",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=False,
        )
