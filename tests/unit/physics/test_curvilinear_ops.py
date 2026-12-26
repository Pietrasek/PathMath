"""Unit tests for curvilinear operators and vector identities in both spherical conventions."""

from __future__ import annotations

import sympy as sp

from math_engine.rules.physics.curvilinear_ops import (
    _get_coord_spec,
    compute_curvilinear_operator,
)
from math_engine.verifier.dimensional import verify_curvilinear_operator


def test_div_of_curl_is_zero_in_cylindrical_and_spherical() -> None:
    for sys_name, conv in (
        ("cylindrical", "iso_physics"),
        ("spherical", "iso_physics"),
        ("spherical", "math_us"),
    ):
        spec = _get_coord_spec(sys_name, conv)  # type: ignore[arg-type]
        c1, c2, c3 = spec.coords
        field = [c1**2 * sp.sin(c2), c1 * sp.cos(c3), c1**2 * sp.cos(c2) * sp.sin(c3)]
        curl_res, _, _ = compute_curvilinear_operator("curl", spec, field)
        div_curl, _, _ = compute_curvilinear_operator("div", spec, curl_res)
        assert sp.simplify(sp.trigsimp(div_curl)) == 0, f"{sys_name}/{conv}: {div_curl}"


def test_curl_of_grad_is_zero_in_cylindrical_and_spherical() -> None:
    for sys_name, conv in (
        ("cylindrical", "iso_physics"),
        ("spherical", "iso_physics"),
        ("spherical", "math_us"),
    ):
        spec = _get_coord_spec(sys_name, conv)  # type: ignore[arg-type]
        c1, c2, c3 = spec.coords
        scalar = c1**3 * sp.sin(c2) * sp.cos(c3)
        grad_res, _, _ = compute_curvilinear_operator("grad", spec, scalar)
        curl_grad, _, _ = compute_curvilinear_operator("curl", spec, grad_res)
        assert all(sp.simplify(sp.trigsimp(c)) == 0 for c in curl_grad), (
            f"{sys_name}/{conv}: {curl_grad}"
        )


def test_spherical_iso_physics_and_math_us_cartesian_equivalence() -> None:
    for conv in ("iso_physics", "math_us"):
        spec = _get_coord_spec("spherical", conv)  # type: ignore[arg-type]
        r, th, ph = spec.coords
        pol = th if conv == "iso_physics" else ph
        az = ph if conv == "iso_physics" else th

        # Laplacian of r^2 cos(pol) = 4 cos(pol)
        lap_res, _, _ = compute_curvilinear_operator("laplacian", spec, r**2 * sp.cos(pol))
        assert sp.simplify(lap_res - 4 * sp.cos(pol)) == 0
        ver = verify_curvilinear_operator(
            "laplacian",
            "spherical",
            conv,
            r**2 * sp.cos(pol),
            lap_res,
            spec.coords,  # type: ignore[arg-type]
        )
        assert ver.status == "passed" and ver.dimensional_ok is True

        # Curl of azimuthal field r * sin(pol) e_az = 2 cos(pol) e_r - 2 sin(pol) e_pol
        vec = (
            [sp.Integer(0), sp.Integer(0), r * sp.sin(pol)]
            if conv == "iso_physics"
            else [sp.Integer(0), r * sp.sin(pol), sp.Integer(0)]
        )
        _ = az
        curl_res, _, _ = compute_curvilinear_operator("curl", spec, vec)
        ver_c = verify_curvilinear_operator(
            "curl",
            "spherical",
            conv,
            vec,
            curl_res,
            spec.coords,  # type: ignore[arg-type]
        )
        assert ver_c.status == "passed" and ver_c.dimensional_ok is True
