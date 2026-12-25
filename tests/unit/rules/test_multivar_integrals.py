"""Unit tests for Sprint 06 multiple integrals, spherical conventions, line integrals, 3D plots."""

from __future__ import annotations

import sympy as sp

from math_engine import solve_expression
from math_engine.plots.multivar_plots import (
    MAX_SURFACE_GRID,
    MAX_VECTOR_2D_GRID,
    MAX_VECTOR_3D_GRID,
    build_surface_and_contour_plots,
    build_vector_field_2d_plot,
    build_vector_field_3d_plot,
)
from math_engine.verifier.multivar_integral_verifier import (
    verify_iterated_integral,
    verify_line_integral_scalar,
    verify_line_integral_vector,
)
from shared_schemas import ConventionProfile


def _collect_rule_ids(steps: list) -> set[str]:
    out: set[str] = set()
    for s in steps:
        out.add(s.rule_id)
        if s.substeps:
            out.update(_collect_rule_ids(s.substeps))
    return out


def test_iterated_double_and_triple_integrals() -> None:
    d_doc = solve_expression(
        r"\int_{0}^{1} \int_{0}^{2} (x^2 + y) \, dy \, dx",
        detail_level="detailed",
    )
    assert d_doc.status == "solved"
    assert d_doc.verification_summary.all_steps_verified is True
    assert "multivar_integral_numeric" in d_doc.verification_summary.methods_used
    ids = _collect_rule_ids(d_doc.steps)
    assert "multivar.integral.antiderivative" in ids
    assert "multivar.integral.newton_leibniz" in ids
    assert len(d_doc.plots) == 2
    assert {p.type for p in d_doc.plots} == {"surface_3d", "contour_2d"}

    t_doc = solve_expression(
        r"\int_{0}^{1} \int_{0}^{1-x} \int_{0}^{1-x-y} 1 \, dz \, dy \, dx",
        detail_level="detailed",
    )
    assert t_doc.status == "solved"
    assert t_doc.result is not None
    assert t_doc.result.latex.replace(" ", "") in (r"\frac{1}{6}", "1/6")


def test_polar_and_cylindrical_integrals() -> None:
    p_doc = solve_expression(
        r"\operatorname{polarint}(x^2 + y^2, 0, 2, 0, 2\pi)",
        detail_level="detailed",
    )
    assert p_doc.status == "solved"
    assert "multivar.integral.polar.jacobian" in _collect_rule_ids(p_doc.steps)
    assert any(p.type == "surface_3d" for p in p_doc.plots)

    auto_disk = solve_expression(
        r"\int_{-2}^{2} \int_{-\sqrt{4-x^2}}^{\sqrt{4-x^2}} (x^2 + y^2) \, dy \, dx",
        detail_level="standard",
    )
    assert auto_disk.status == "solved"
    assert "multivar.integral.polar.transform" in _collect_rule_ids(auto_disk.steps)

    c_doc = solve_expression(
        r"\operatorname{cylindricalint}(x^2 + y^2, 2, 3)",
        detail_level="detailed",
    )
    assert c_doc.status == "solved"
    assert "multivar.integral.cylindrical.jacobian" in _collect_rule_ids(c_doc.steps)


def test_spherical_conventions_iso_vs_math_us() -> None:
    iso = solve_expression(
        r"\operatorname{sphericalint}(x^2 + y^2 + z^2, 2)",
        conventions=ConventionProfile(spherical="iso_physics"),
        detail_level="detailed",
    )
    math_us = solve_expression(
        r"\operatorname{sphericalint}(x^2 + y^2 + z^2, 2)",
        conventions=ConventionProfile(spherical="math_us"),
        detail_level="detailed",
    )
    assert iso.status == "solved" and math_us.status == "solved"
    iso_ids = _collect_rule_ids(iso.steps)
    us_ids = _collect_rule_ids(math_us.steps)
    assert "multivar.integral.spherical.jacobian_iso" in iso_ids
    assert "multivar.integral.spherical.jacobian_math_us" in us_ids
    assert any(
        r"\sin(\theta)" in s.equation_line_latex or r"\sin\theta" in s.equation_line_latex
        for s in iso.steps
    )
    assert any(
        r"\sin(\phi)" in s.equation_line_latex or r"\sin\phi" in s.equation_line_latex
        for s in math_us.steps
    )
    assert any(r"\rho" in s.equation_line_latex for s in math_us.steps)
    assert iso.result is not None and math_us.result is not None
    assert iso.result.latex == math_us.result.latex
    assert any(p.type == "surface_3d" for p in iso.plots)


def test_line_integrals_scalar_vector_and_domain_error() -> None:
    s_doc = solve_expression(
        r"\operatorname{lineint}(x^2 + y^2, (2\cos(t), 2\sin(t)), t, 0, \pi)",
        detail_level="detailed",
    )
    assert s_doc.status == "solved"
    assert "multivar.integral.line.arc_length" in _collect_rule_ids(s_doc.steps)
    assert any(p.type == "surface_3d" for p in s_doc.plots)

    v2_doc = solve_expression(
        r"\operatorname{lineintvec}((-y, x), (\cos(t), \sin(t)), t, 0, 2\pi)",
        detail_level="detailed",
    )
    assert v2_doc.status == "solved"
    assert "multivar.integral.line.dot_product" in _collect_rule_ids(v2_doc.steps)
    assert any(p.type == "vector_field_2d" for p in v2_doc.plots)

    v3_doc = solve_expression(
        r"\operatorname{lineintvec}((y, x, z), (\cos(t), \sin(t), t), t, 0, 2\pi)",
        detail_level="detailed",
    )
    assert v3_doc.status == "solved"
    assert any(p.type == "vector_field_3d" for p in v3_doc.plots)

    bad_doc = solve_expression(r"\operatorname{lineintvec}((x, y), (t, t, t), t, 0, 1)")
    assert bad_doc.status == "domain_error"
    assert bad_doc.diagnostics.error is not None
    assert bad_doc.diagnostics.error.code == "INVALID_VECTOR_DIM"


def test_verifier_and_plot_grid_caps() -> None:
    x, y, z, t = sp.symbols("x y z t", real=True)
    assert (
        verify_iterated_integral(x**2 + y, [(x, 0, 1), (y, 0, 2)], sp.Rational(8, 3)).status
        == "passed"
    )
    assert (
        verify_iterated_integral(x**2 + y, [(x, 0, 1), (y, 0, 2)], sp.Rational(9, 3)).status
        == "failed"
    )
    assert (
        verify_line_integral_scalar(
            1, [sp.cos(t), sp.sin(t)], [x, y], t, 0, 2 * sp.pi, 2 * sp.pi
        ).status
        == "passed"
    )
    assert (
        verify_line_integral_vector(
            [-y, x], [sp.cos(t), sp.sin(t)], [x, y], t, 0, 2 * sp.pi, 2 * sp.pi
        ).status
        == "passed"
    )

    # Hard grid caps enforced even when oversized grid_n is requested
    surf_plots = build_surface_and_contour_plots(x**2 + y**2, x, y, grid_n=200)
    assert len(surf_plots[0].series[0]["x"]) <= MAX_SURFACE_GRID
    assert len(surf_plots[0].series[0]["y"]) <= MAX_SURFACE_GRID

    vf2 = build_vector_field_2d_plot(-y, x, x, y, grid_n=100)
    assert vf2 is not None
    assert len(vf2.series[0]["x"]) <= MAX_VECTOR_2D_GRID**2

    vf3 = build_vector_field_3d_plot([y, -x, z], [x, y, z], grid_n=50)
    assert vf3 is not None
    assert len(vf3.series[0]["x"]) <= MAX_VECTOR_3D_GRID**3
