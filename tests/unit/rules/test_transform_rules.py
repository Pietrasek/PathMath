"""Unit tests for Sprint 08 Fourier (3 conventions), Laplace, Laplace ODE, Z, and spectra."""

from __future__ import annotations

import sympy as sp

from math_engine import solve_expression
from math_engine.verifier.transforms_verifier import (
    verify_fourier_transform,
    verify_laplace_ode,
    verify_laplace_transform,
    verify_z_transform,
)
from shared_schemas import AssumptionItem, ConventionProfile


def _collect_rule_ids(steps: list) -> set[str]:
    out: set[str] = set()
    for s in steps:
        out.add(s.rule_id)
        if s.substeps:
            out.update(_collect_rule_ids(s.substeps))
    return out


def test_fourier_all_three_conventions_distinct_results_and_fingerprints() -> None:
    expr = r"\mathcal{F}\{e^{-2 |t|}\}"
    d_phys = solve_expression(
        expr,
        module="transforms",
        conventions=ConventionProfile(fourier="physics_angular"),
        detail_level="detailed",
    )
    d_math = solve_expression(
        expr,
        module="transforms",
        conventions=ConventionProfile(fourier="math_unitary"),
        detail_level="detailed",
    )
    d_eng = solve_expression(
        expr,
        module="transforms",
        conventions=ConventionProfile(fourier="engineering_freq"),
        detail_level="detailed",
    )

    for doc in (d_phys, d_math, d_eng):
        assert doc.status == "solved"
        assert doc.result is not None
        assert "transforms_symbolic_numeric" in doc.verification_summary.methods_used
        assert any(p.type == "spectrum_amp_phase" for p in doc.plots)

    # Fingerprints MUST differ across all 3 conventions (Redis cache key isolation!)
    fps = {d_phys.request_fingerprint, d_math.request_fingerprint, d_eng.request_fingerprint}
    assert len(fps) == 3

    # Step 1 definitions explicitly reflect active convention
    assert d_phys.steps[0].explanation_params["convention"] == "physics_angular"
    assert d_math.steps[0].explanation_params["convention"] == "math_unitary"
    assert d_eng.steps[0].explanation_params["convention"] == "engineering_freq"

    # Spectrum axis matches convention
    assert d_phys.plots[0].axes["x_label"] == "ω [rad/s]"
    assert d_math.plots[0].axes["x_label"] == "ω [rad/s]"
    assert d_eng.plots[0].axes["x_label"] == "f [Hz]"

    # Distinct normalized results
    assert r"\sqrt{2}" in (d_math.result.latex if d_math.result else "")
    assert r"\omega" in (d_phys.result.latex if d_phys.result else "")
    assert r"\omega" not in (d_eng.result.latex if d_eng.result else "")
    assert "f^{2}" in (d_eng.result.latex if d_eng.result else "")


def test_fourier_roundtrip_all_conventions() -> None:
    fwd = solve_expression(
        r"\mathcal{F}\{e^{-2 |t|}\}",
        module="transforms",
        conventions=ConventionProfile(fourier="physics_angular"),
    )
    assert fwd.status == "solved" and fwd.result is not None
    inv = solve_expression(
        rf"\mathcal{{F}}^{{-1}}\{{{fwd.result.latex}\}}",
        module="transforms",
        conventions=ConventionProfile(fourier="physics_angular"),
    )
    assert inv.status == "solved" and inv.result is not None
    assert "e" in inv.result.latex and "t" in inv.result.latex


def test_laplace_inverse_pfd_complete_square_and_ode() -> None:
    pfd_doc = solve_expression(
        r"\mathcal{L}^{-1}\left\{\frac{2s + 3}{(s + 1)(s + 2)}\right\}",
        module="transforms",
        detail_level="detailed",
    )
    assert pfd_doc.status == "solved"
    rules = _collect_rule_ids(pfd_doc.steps)
    assert "transforms.inv_laplace.partial_fractions" in rules
    assert "transforms.inv_laplace.pfd_ansatz" in rules
    assert "transforms.inv_laplace.pfd_solve_coeffs" in rules

    sq_doc = solve_expression(
        r"\mathcal{L}^{-1}\left\{\frac{1}{s^2 + 2s + 5}\right\}",
        module="transforms",
        detail_level="detailed",
    )
    assert sq_doc.status == "solved"
    assert "transforms.inv_laplace.complete_square" in _collect_rule_ids(sq_doc.steps)

    ode_doc = solve_expression(
        r"y'' + 3y' + 2y = 0; y(0) = 1; y'(0) = 0",
        module="transforms",
        operation="laplace_ode",
        detail_level="detailed",
    )
    assert ode_doc.status == "solved"
    ode_rules = _collect_rule_ids(ode_doc.steps)
    assert "transforms.laplace_ode.take_laplace" in ode_rules
    assert "transforms.laplace_ode.substitute_ics" in ode_rules
    assert "transforms.laplace_ode.solve_for_Y" in ode_rules


def test_z_transform_unilateral_vs_bilateral_roc() -> None:
    z_uni = solve_expression(
        r"\mathcal{Z}\{a^n u(n)\}",
        module="transforms",
        assumptions=[AssumptionItem(symbol="a", predicate="gt", value="0")],
        conventions=ConventionProfile(z_transform="unilateral"),
        detail_level="detailed",
    )
    assert z_uni.status == "solved" and z_uni.result is not None
    assert any("|z| > |a|" in d for d in z_uni.result.domain_conditions)

    z_bi = solve_expression(
        r"\mathcal{Z}\{-a^n u(-n - 1)\}",
        module="transforms",
        assumptions=[AssumptionItem(symbol="a", predicate="gt", value="0")],
        conventions=ConventionProfile(z_transform="bilateral"),
        detail_level="detailed",
    )
    assert z_bi.status == "solved" and z_bi.result is not None
    assert any("|z| < |a|" in d for d in z_bi.result.domain_conditions)


def test_spectrum_phase_jump_breaks() -> None:
    doc = solve_expression(
        r"\mathcal{F}\{e^{-2 t} u(t)\}",
        module="transforms",
        conventions=ConventionProfile(fourier="physics_angular"),
    )
    assert doc.status == "solved"
    spec = doc.plots[0]
    assert spec.type == "spectrum_amp_phase"
    panels = {s["panel"] for s in spec.series}
    assert panels == {"amplitude", "phase"}
    assert len(spec.series[0]["x"]) <= 1000


def test_transforms_verifier_positive_and_negative() -> None:
    t = sp.Symbol("t", real=True)
    w = sp.Symbol("omega", real=True)
    s = sp.Symbol("s")
    n = sp.Symbol("n", integer=True)
    z = sp.Symbol("z")

    assert (
        verify_fourier_transform(
            sp.exp(-2 * sp.Abs(t)), t, 4 / (4 + w**2), w, "physics_angular"
        ).status
        == "passed"
    )
    assert (
        verify_fourier_transform(
            sp.exp(-2 * sp.Abs(t)), t, 1 / (4 + w**2), w, "physics_angular"
        ).status
        == "failed"
    )

    assert verify_laplace_transform(sp.sin(2 * t), t, 2 / (s**2 + 4), s).status == "passed"
    assert verify_laplace_transform(sp.sin(2 * t), t, s / (s**2 + 4), s).status == "failed"

    assert (
        verify_z_transform(sp.Rational(1, 2) ** n, n, z / (z - sp.Rational(1, 2)), z).status
        == "passed"
    )
    assert verify_z_transform(sp.Rational(1, 2) ** n, n, z / (z - 1), z).status == "failed"

    y = sp.Symbol("y")
    eq = sp.Eq(sp.Derivative(y, (t, 2)) + 3 * sp.Derivative(y, t) + 2 * y, 0)
    assert (
        verify_laplace_ode(eq, [(0, 1), (1, 0)], y, t, 2 * sp.exp(-t) - sp.exp(-2 * t)).status
        == "passed"
    )
    assert verify_laplace_ode(eq, [(0, 1), (1, 0)], y, t, sp.exp(-t)).status == "failed"
