"""Unit tests for Sprint 04 ODE rules and independent substitution verifier."""

from __future__ import annotations

import sympy as sp

from math_engine import solve_expression
from math_engine.verifier.ode_verifier import InitialCondition, verify_ode_solution
from shared_schemas import StepNode


def _collect_rules(steps: list[StepNode]) -> set[str]:
    out: set[str] = set()
    for s in steps:
        out.add(s.rule_id)
        out.update(_collect_rules(s.substeps))
    return out


def test_separable_ode_emits_separation_and_integration_steps() -> None:
    doc = solve_expression(
        r"\frac{dy}{dx} = x y", module="ode", operation="ode", detail_level="detailed"
    )
    assert doc.status == "solved"
    assert doc.verification_summary.all_steps_verified is True
    rules = _collect_rules(doc.steps)
    assert "calculus.ode.separable.separate" in rules
    assert "calculus.ode.separable.integrate_both" in rules
    assert doc.result is not None
    assert "ode_substitution" in doc.verification_summary.methods_used


def test_linear_first_order_integrating_factor() -> None:
    doc = solve_expression(
        r"y' + y = e^{-x}", module="ode", operation="ode", detail_level="detailed"
    )
    assert doc.status == "solved"
    rules = _collect_rules(doc.steps)
    assert "calculus.ode.linear.integrating_factor" in rules
    assert "calculus.ode.linear.multiply_mu" in rules
    assert "calculus.ode.linear.isolate_y" in rules


def test_bernoulli_ode_substitution() -> None:
    doc = solve_expression(
        r"y' + y = x y^2", module="ode", operation="ode", detail_level="detailed"
    )
    assert doc.status == "solved"
    rules = _collect_rules(doc.steps)
    assert "calculus.ode.bernoulli.substitute" in rules
    assert "calculus.ode.bernoulli.back_substitute" in rules


def test_exact_ode_verifies_partial_derivatives() -> None:
    doc = solve_expression(
        r"(2xy + 1)dx + (x^2 + 2y)dy = 0",
        module="ode",
        operation="ode",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    rules = _collect_rules(doc.steps)
    assert "calculus.ode.exact.check_condition" in rules
    assert "calculus.ode.exact.partial_m" in rules
    assert "calculus.ode.exact.partial_n" in rules
    assert doc.result is not None and "C_1" in doc.result.latex


def test_second_order_real_repeated_complex_roots() -> None:
    for latex in (r"y'' - 3y' + 2y = 0", r"y'' + 4y' + 4y = 0", r"y'' + 4y = 0"):
        doc = solve_expression(latex, module="ode", operation="ode", detail_level="detailed")
        assert doc.status == "solved", latex
        rules = _collect_rules(doc.steps)
        assert "calculus.ode.characteristic_equation" in rules
        assert "calculus.ode.homogeneous_solution" in rules


def test_second_order_undetermined_coeffs_and_resonance() -> None:
    doc = solve_expression(
        r"y'' - 2y' + y = e^{x}", module="ode", operation="ode", detail_level="detailed"
    )
    assert doc.status == "solved"
    rules = _collect_rules(doc.steps)
    assert "calculus.ode.undetermined_coeffs" in rules
    assert "calculus.ode.general_solution" in rules


def test_variation_of_parameters_sec() -> None:
    doc = solve_expression(
        r"y'' + y = \sec(x)", module="ode", operation="ode", detail_level="detailed"
    )
    assert doc.status == "solved"
    rules = _collect_rules(doc.steps)
    assert "calculus.ode.vop.wronskian" in rules
    assert "calculus.ode.vop.particular" in rules


def test_second_order_ivp_solves_constants_step_by_step() -> None:
    doc = solve_expression(
        r"y'' - 3y' + 2y = 0; y(0) = 1, y'(0) = 0",
        module="ode",
        operation="ode_ivp",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert doc.result is not None
    assert "2" in doc.result.latex and "e^{2" in doc.result.latex
    assert "C_1" not in doc.result.latex and "C_2" not in doc.result.latex
    rules = _collect_rules(doc.steps)
    assert "calculus.ode.ivp.differentiate" in rules
    assert "calculus.ode.ivp.substitute_ic" in rules
    assert "calculus.ode.ivp.solve_system_step" in rules
    assert "calculus.ode.ivp.solve_constants" in rules
    assert "calculus.ode.ivp.particular_solution" in rules
    diff_step = next(s for s in doc.steps if s.rule_id == "calculus.ode.ivp.differentiate")
    assert "e^{2 x}" in diff_step.after_latex and "C_{1} e^{x}" in diff_step.after_latex


def test_ode_verifier_rejects_wrong_solution_and_bad_ic() -> None:
    x = sp.Symbol("x", real=True)
    y = sp.Function("y")
    residual = sp.Derivative(y(x), x) + 2 * y(x)
    assert (
        verify_ode_solution(residual, 3 * sp.exp(-2 * x), x, y, [InitialCondition(0, 0, 3)]).status
        == "passed"
    )
    assert verify_ode_solution(residual, 3 * sp.exp(2 * x), x, y).status == "failed"
    assert (
        verify_ode_solution(residual, 3 * sp.exp(-2 * x), x, y, [InitialCondition(0, 0, 5)]).status
        == "failed"
    )


def test_ode_autodetect_from_home_bar() -> None:
    doc = solve_expression(
        r"y'' - 3y' + 2y = 0; y(0) = 1, y'(0) = 0", module="auto", detail_level="detailed"
    )
    assert doc.status == "solved"
    assert doc.problem.module == "ode"
    assert doc.problem.operation == "ode_ivp"
