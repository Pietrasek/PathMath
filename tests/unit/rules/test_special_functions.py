"""Unit tests for Sprint 07 special functions, 50-digit mpmath verifier, and pole-safe plots."""

from __future__ import annotations

import pytest
import sympy as sp

from math_engine import solve_expression
from math_engine.verifier.special_verifier import (
    verify_special_derivative,
    verify_special_equality,
    verify_special_integral,
)
from shared_schemas import AssumptionItem


def _collect_rule_ids(steps: list) -> set[str]:
    out: set[str] = set()
    for s in steps:
        out.add(s.rule_id)
        if s.substeps:
            out.update(_collect_rule_ids(s.substeps))
    return out


def test_gam_001_precision_and_required_rules() -> None:
    doc = solve_expression(
        r"\int_{0}^{\infty} x^3 e^{-a x}\,dx",
        module="special_functions",
        operation="definite_integral",
        assumptions=[AssumptionItem(symbol="a", predicate="gt", value="0")],
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert doc.result is not None
    assert "a^{4}" in doc.result.latex or "a^4" in doc.result.latex
    assert "6" in doc.result.latex
    assert "special_mpmath_50" in doc.verification_summary.methods_used
    assert doc.verification_summary.max_numeric_error is not None
    assert doc.verification_summary.max_numeric_error < 1e-40

    rules = _collect_rule_ids(doc.steps)
    assert "calculus.integral.u_substitution" in rules
    assert "special.gamma.definition_integral" in rules
    assert "special.gamma.recurrence_integer" in rules
    assert len(doc.plots) >= 1


def test_gamma_euler_reflection_and_poles() -> None:
    doc_neg_half = solve_expression(
        r"\Gamma(-\frac{1}{2})", module="special_functions", detail_level="detailed"
    )
    assert doc_neg_half.status == "solved"
    assert doc_neg_half.result is not None
    assert doc_neg_half.result.latex == r"-2 \cdot \sqrt{\pi}"
    assert "special.gamma.euler_reflection" in _collect_rule_ids(doc_neg_half.steps)
    assert doc_neg_half.plots
    plot = doc_neg_half.plots[0]
    assert plot.type == "cartesian_2d"
    assert any(a["kind"] == "vertical_asymptote" and a["x"] == 0.0 for a in plot.annotations)
    assert None in plot.series[0]["y"]

    for pole in (r"\Gamma(0)", r"\Gamma(-1)", r"\Gamma(-5)"):
        err_doc = solve_expression(pole, module="special_functions")
        assert err_doc.status == "domain_error"
        assert err_doc.diagnostics.error is not None
        assert err_doc.diagnostics.error.code == "GAMMA_POLE"


def test_beta_function_and_poles() -> None:
    doc = solve_expression(
        r"B(\frac{3}{2}, \frac{5}{2})", module="special_functions", detail_level="detailed"
    )
    assert doc.status == "solved"
    assert doc.result is not None
    assert doc.result.latex == r"\frac{\pi}{16}"
    rules = _collect_rule_ids(doc.steps)
    assert "special.beta.symmetry" not in rules
    assert "special.beta.gamma_relation" in rules
    assert "special.beta.eval_numerator" in rules
    assert "special.beta.eval_denominator" in rules

    doc_swap = solve_expression(r"B(3, 2)", module="special_functions", detail_level="detailed")
    assert doc_swap.status == "solved"
    assert doc_swap.steps[0].rule_id == "special.beta.symmetry"
    assert doc_swap.steps[0].after_latex == doc_swap.steps[1].before_latex

    pole_doc = solve_expression(r"B(0, 3)", module="special_functions")
    assert pole_doc.status == "domain_error"
    assert pole_doc.diagnostics.error is not None
    assert pole_doc.diagnostics.error.code == "BETA_POLE"


def test_bessel_functions_and_ode() -> None:
    j_half = solve_expression(r"J_{\frac{1}{2}}(x)", module="special_functions")
    assert j_half.status == "solved"
    assert "sin" in (j_half.result.latex if j_half.result else "")

    j_weighted = solve_expression(
        r"\frac{d}{dx}(x J_{1}(x))", module="special_functions", operation="derivative"
    )
    assert j_weighted.status == "solved"
    assert "special.bessel.derivative_weighted" in _collect_rule_ids(j_weighted.steps)

    y_zero = solve_expression(r"Y_{0}(0)", module="special_functions")
    assert y_zero.status == "domain_error"
    assert y_zero.diagnostics.error is not None
    assert y_zero.diagnostics.error.code == "BESSEL_SINGULARITY"

    ode_doc = solve_expression(r"x^2 y'' + x y' + (x^2 - 4) y = 0", module="special_functions")
    assert ode_doc.status == "solved"
    assert ode_doc.result is not None
    assert "J_{2}" in ode_doc.result.latex and "Y_{2}" in ode_doc.result.latex


def test_erf_erfc_and_gaussian() -> None:
    comp = solve_expression(
        r"\operatorname{erf}(x) + \operatorname{erfc}(x)", module="special_functions"
    )
    assert comp.status == "solved"
    assert comp.result is not None and comp.result.latex == "1"

    gauss = solve_expression(
        r"\int_{0}^{\infty} e^{-x^2}\,dx",
        module="special_functions",
        operation="definite_integral",
    )
    assert gauss.status == "solved"
    assert gauss.result is not None and "\\sqrt{\\pi}" in gauss.result.latex
    assert "special_mpmath_50" in gauss.verification_summary.methods_used


def test_zeta_values_pole_and_asymptote_plot() -> None:
    z2 = solve_expression(r"\zeta(2)", module="special_functions", detail_level="detailed")
    assert z2.status == "solved"
    assert z2.result is not None and "6" in z2.result.latex and "\\pi" in z2.result.latex
    assert z2.plots
    zeta_plot = z2.plots[0]
    assert any(a["kind"] == "vertical_asymptote" and a["x"] == 1.0 for a in zeta_plot.annotations)
    assert None in zeta_plot.series[0]["y"]

    z1 = solve_expression(r"\zeta(1)", module="special_functions")
    assert z1.status == "domain_error"
    assert z1.diagnostics.error is not None
    assert z1.diagnostics.error.code == "ZETA_POLE"


def test_special_verifier_positive_and_negative() -> None:
    assert (
        verify_special_equality(sp.gamma(sp.Rational(5, 2)), 3 * sp.sqrt(sp.pi) / 4).status
        == "passed"
    )
    assert verify_special_equality(sp.gamma(sp.Rational(5, 2)), sp.sqrt(sp.pi)).status == "failed"

    x = sp.Symbol("x", real=True)
    assert (
        verify_special_derivative(sp.erf(x), x, 2 / sp.sqrt(sp.pi) * sp.exp(-(x**2))).status
        == "passed"
    )
    assert verify_special_derivative(sp.erf(x), x, sp.exp(-(x**2))).status == "failed"

    assert (
        verify_special_integral(sp.exp(-(x**2)), x, 0, sp.oo, sp.sqrt(sp.pi) / 2).status == "passed"
    )
    assert verify_special_integral(sp.exp(-(x**2)), x, 0, sp.oo, sp.sqrt(sp.pi)).status == "failed"
    _ = pytest
