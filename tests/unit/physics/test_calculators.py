"""Unit tests for Sprint 10 thematic physics calculators."""

from __future__ import annotations

import math

import mpmath as mp
import pytest
import sympy as sp

from math_engine import solve_expression
from math_engine.context.conventions import resolve_conventions
from math_engine.plots.physics_plots import build_bode_rlc_plot, build_wavefunction_1d_plot
from shared_schemas import ConventionProfile


def _all_steps_dimensional_ok(doc) -> bool:  # type: ignore[no-untyped-def]
    for step in doc.steps:
        if step.verification.dimensional_ok is not True:
            return False
        for sub in step.substeps:
            if sub.verification.dimensional_ok is not True:
                return False
    return True


class TestRlcConventionsAndPlots:
    def test_rlc_defaults_to_j_convention(self) -> None:
        doc = solve_expression(
            (
                r"R = 100\,\mathrm{\Omega}; L = 10\,\mathrm{mH}; C = 1\,"
                r"\mathrm{\mu F}; \omega = 20000\,\mathrm{rad/s}"
            ),
            module="physics_rlc",
            operation="rlc_impedance_series",
            detail_level="detailed",
        )
        assert doc.status == "solved"
        assert doc.problem.conventions.imaginary_unit == "j"
        assert doc.result.latex is not None and "j" in doc.result.latex
        assert "i" not in doc.result.latex.replace(r"\mathrm{\Omega}", "")
        assert _all_steps_dimensional_ok(doc)
        assert any(p.type == "bode_rlc" for p in doc.plots)

    def test_rlc_respects_explicit_i_override(self) -> None:
        conv = ConventionProfile(imaginary_unit="i")
        assert "imaginary_unit" in conv.model_fields_set
        assert (
            resolve_conventions(conv, "physics_rlc", explicit_imaginary_unit=True).imaginary_unit
            == "i"
        )
        doc = solve_expression(
            (
                r"R = 100\,\mathrm{\Omega}; L = 10\,\mathrm{mH}; C = 1\,"
                r"\mathrm{\mu F}; \omega = 20000\,\mathrm{rad/s}"
            ),
            module="physics_rlc",
            operation="rlc_impedance_series",
            conventions=conv,
            detail_level="detailed",
        )
        assert doc.status == "solved"
        assert doc.problem.conventions.imaginary_unit == "i"
        assert doc.result.latex is not None and "i" in doc.result.latex
        assert "j" not in doc.result.latex

    def test_rlc_auto_module_still_defaults_to_j(self) -> None:
        doc = solve_expression(
            r"R = 10\,\mathrm{\Omega}; L = 10\,\mathrm{mH}; C = 1\,\mathrm{\mu F}",
            module="auto",
            operation="rlc_resonance",
        )
        assert doc.status == "solved"
        assert doc.problem.module == "physics_rlc"
        assert doc.problem.conventions.imaginary_unit == "j"
        assert any(p.type == "bode_rlc" for p in doc.plots)

    def test_rlc_transient_laplace_ode_verified(self) -> None:
        doc = solve_expression(
            r"R = 2\,\mathrm{\Omega}; L = 1\,\mathrm{H}; C = 0.5\,\mathrm{F}; V_0 = 10\,\mathrm{V}",
            module="physics_rlc",
            operation="rlc_transient_laplace:step",
            detail_level="detailed",
        )
        assert doc.status == "solved"
        assert doc.result.unit == "A"
        assert _all_steps_dimensional_ok(doc)
        assert any(s.rule_id == "physics.rlc.verify_ode" for s in doc.steps)
        assert any(p.type == "bode_rlc" for p in doc.plots)
        # Verify analytical solution i(t) = 10 * exp(-t) * sin(t) satisfies ODE
        t = sp.Symbol("t", real=True)
        i_expr = 10 * sp.exp(-t) * sp.sin(t)
        assert sp.simplify(1 * sp.diff(i_expr, t, 2) + 2 * sp.diff(i_expr, t) + 2 * i_expr) == 0

    def test_bode_rlc_plot_limits_and_finite_values(self) -> None:
        plot = build_bode_rlc_plot(100.0, 0.01, 1e-6, topology="bandpass", imaginary_unit="j")
        assert plot.type == "bode_rlc"
        assert len(plot.series) == 2
        for ser in plot.series:
            xs = ser["x"]
            ys = ser["y"]
            assert len(xs) <= 400
            assert all(x > 0 and math.isfinite(x) for x in xs)
            assert all(math.isfinite(y) for y in ys)


class TestThermodynamicsCalculator:
    def test_carnot_converts_celsius_to_kelvin_explicitly(self) -> None:
        doc = solve_expression(
            r"T_c = 27^\circ\mathrm{C}; T_h = 327^\circ\mathrm{C}",
            module="physics_thermo",
            operation="thermo_carnot",
            detail_level="detailed",
        )
        assert doc.status == "solved"
        assert _all_steps_dimensional_ok(doc)
        temp_steps = [s for s in doc.steps if s.rule_id == "physics.thermo.convert_temp_to_kelvin"]
        assert len(temp_steps) == 2
        eta = float(doc.result.numeric_approx or "0")
        expected = 1.0 - (27.0 + 273.15) / (327.0 + 273.15)
        assert abs(eta - expected) < 1e-5

    def test_thermo_rejects_negative_kelvin(self) -> None:
        doc = solve_expression(
            r"n = 1\,\mathrm{mol}; T = -300^\circ\mathrm{C}; V = 10\,\mathrm{L}",
            module="physics_thermo",
            operation="thermo_ideal_gas:p",
        )
        assert doc.status == "domain_error"
        assert doc.diagnostics.error is not None
        assert doc.diagnostics.error.code == "NONPOSITIVE_KELVIN_TEMP"

    def test_carnot_rejects_tc_ge_th(self) -> None:
        doc = solve_expression(
            r"T_c = 500\,\mathrm{K}; T_h = 300\,\mathrm{K}",
            module="physics_thermo",
            operation="thermo_carnot",
        )
        assert doc.status == "domain_error"
        assert doc.diagnostics.error is not None
        assert doc.diagnostics.error.code == "INVALID_CARNOT_TEMPS"


class TestQuantum1DCalculator:
    @pytest.mark.parametrize("n", [1, 2, 3])
    def test_well_normalization_mpmath_quad(self, n: int) -> None:
        doc = solve_expression(
            f"n = {n}; L = 1\\,\\mathrm{{nm}}",
            module="physics_qm_1d",
            operation="qm_well_wavefunction",
            detail_level="detailed",
        )
        assert doc.status == "solved"
        assert _all_steps_dimensional_ok(doc)
        norm_step = next(s for s in doc.steps if s.rule_id == "physics.qm.verify_normalization")
        assert norm_step.verification.numeric_max_error is not None
        assert norm_step.verification.numeric_max_error < 1e-12
        assert any(p.type == "wavefunction_1d" for p in doc.plots)
        # Independent check
        with mp.workdps(50):
            integral = mp.quad(lambda u: 2 * (mp.sin(n * mp.pi * u) ** 2), [0, 1])
            assert abs(integral - 1) < mp.mpf("1e-12")

    @pytest.mark.parametrize("n", [0, 1, 2, 3])
    def test_qho_normalization_and_heisenberg(self, n: int) -> None:
        doc = solve_expression(
            f"n = {n}",
            module="physics_qm_1d",
            operation="qm_qho_wavefunction",
            detail_level="detailed",
        )
        assert doc.status == "solved"
        assert _all_steps_dimensional_ok(doc)
        norm_step = next(s for s in doc.steps if s.rule_id == "physics.qm.verify_normalization")
        assert norm_step.verification.numeric_max_error is not None
        assert norm_step.verification.numeric_max_error < 1e-12
        assert any(s.rule_id == "physics.qm.heisenberg_check" for s in doc.steps)
        assert any(p.type == "wavefunction_1d" for p in doc.plots)

    def test_well_rejects_n_zero(self) -> None:
        doc = solve_expression(
            r"n = 0; L = 1\,\mathrm{nm}",
            module="physics_qm_1d",
            operation="qm_well_energy",
        )
        assert doc.status == "domain_error"
        assert doc.diagnostics.error is not None
        assert doc.diagnostics.error.code == "INVALID_QUANTUM_NUMBER"

    def test_wavefunction_plot_limits(self) -> None:
        plot = build_wavefunction_1d_plot(system="qho", n=2)
        assert plot.type == "wavefunction_1d"
        for ser in plot.series:
            assert len(ser["x"]) <= 400
            assert all(math.isfinite(y) for y in ser["y"])


class TestMechanicsCalculator:
    def test_energy_conservation_and_presets(self) -> None:
        doc = solve_expression(
            r"h = 5\,\mathrm{m}; g = 10\,\mathrm{m/s^2}",
            module="physics_mechanics",
            operation="mechanics_energy_conservation:v",
            detail_level="detailed",
        )
        assert doc.status == "solved"
        assert doc.result.unit == "m/s"
        assert float(doc.result.numeric_approx or "0") == pytest.approx(10.0, rel=1e-6)
        assert _all_steps_dimensional_ok(doc)
        assert any(
            a.symbol == "m" and a.source == "physical_preset" for a in doc.problem.assumptions
        )

    def test_projectile_range_converts_degrees(self) -> None:
        doc = solve_expression(
            r"v_0 = 20\,\mathrm{m/s}; \theta = 45^\circ; g = 10\,\mathrm{m/s^2}",
            module="physics_mechanics",
            operation="mechanics_projectile:range",
            detail_level="detailed",
        )
        assert doc.status == "solved"
        assert doc.result.unit == "m"
        assert float(doc.result.numeric_approx or "0") == pytest.approx(40.0, rel=1e-5)
        assert _all_steps_dimensional_ok(doc)
