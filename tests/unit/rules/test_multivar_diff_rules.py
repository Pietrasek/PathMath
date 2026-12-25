"""Unit tests for Sprint 05 multivariable calculus & vector operator rules + verifier."""

from __future__ import annotations

import sympy as sp

from math_engine import solve_expression
from math_engine.verifier.multivar_verifier import (
    classify_sylvester,
    verify_curl,
    verify_divergence,
    verify_gradient,
    verify_hessian_extrema,
    verify_jacobian,
    verify_multivar_taylor,
    verify_partial_derivative,
)


def _collect_rule_ids(steps: list) -> set[str]:
    out: set[str] = set()
    for s in steps:
        out.add(s.rule_id)
        if s.substeps:
            out.update(_collect_rule_ids(s.substeps))
    return out


def test_partial_derivative_and_schwarz_symmetry() -> None:
    doc = solve_expression(
        r"\frac{\partial^2}{\partial x \partial y}(x^3 y^2 + \sin(x y))",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert doc.verification_summary.all_steps_verified is True
    assert "multivar_symbolic_numeric" in doc.verification_summary.methods_used
    ids = _collect_rule_ids(doc.steps)
    assert "multivar.partial.differentiate" in ids
    assert "multivar.partial.schwarz_check" in ids
    assert "held" in doc.steps[0].explanation_params


def test_vector_identity_div_of_curl_is_zero() -> None:
    x, y, z = sp.symbols("x y z", real=True)
    # F = (x^2 y, y^2 z, z^2 x + sin(x y))
    f_vec = [x**2 * y, y**2 * z, z**2 * x + sp.sin(x * y)]
    curl_doc = solve_expression(
        r"\nabla \times \langle x^2 y, y^2 z, z^2 x + \sin(x y) \rangle",
        detail_level="detailed",
    )
    assert curl_doc.status == "solved"
    assert curl_doc.result is not None
    # Now compute div(curl(F))
    div_doc = solve_expression(rf"\nabla \cdot {curl_doc.result.latex}", detail_level="detailed")
    assert div_doc.status == "solved"
    assert div_doc.result is not None
    assert div_doc.result.latex.strip() == "0"
    assert "multivar.divergence.solenoidal" in _collect_rule_ids(div_doc.steps)
    assert (
        verify_curl(
            f_vec,
            [x, y, z],
            [
                sp.diff(f_vec[2], y) - sp.diff(f_vec[1], z),
                sp.diff(f_vec[0], z) - sp.diff(f_vec[2], x),
                sp.diff(f_vec[1], x) - sp.diff(f_vec[0], y),
            ],
        ).status
        == "passed"
    )


def test_vector_identity_curl_of_grad_is_zero() -> None:
    grad_doc = solve_expression(r"\nabla(x^2 y z + \cos(x y))", detail_level="detailed")
    assert grad_doc.status == "solved"
    assert grad_doc.result is not None
    curl_doc = solve_expression(rf"\nabla \times {grad_doc.result.latex}", detail_level="detailed")
    assert curl_doc.status == "solved"
    assert curl_doc.result is not None
    assert curl_doc.result.latex.replace(" ", "") in (r"\left(0,\;0,\;0\right)", "(0,0,0)")
    assert "multivar.curl.irrotational" in _collect_rule_ids(curl_doc.steps)


def test_curl_requires_3d_domain_error() -> None:
    doc = solve_expression(r"\nabla \times \langle x^2, y^2 \rangle")
    assert doc.status == "domain_error"
    assert doc.diagnostics.error is not None
    assert doc.diagnostics.error.code == "CURL_REQUIRES_3D"
    assert doc.diagnostics.error.message_key == "errors.multivar.curl_requires_3d"


def test_jacobian_polar_and_spherical() -> None:
    polar = solve_expression(
        r"\operatorname{jacobian}((r\cos(\theta), r\sin(\theta)), (r, \theta))",
        detail_level="detailed",
    )
    assert polar.status == "solved"
    assert polar.result is not None
    assert polar.result.latex.strip() == "r"
    ids = _collect_rule_ids(polar.steps)
    assert "multivar.jacobian.entry" in ids
    assert "algebra.matrix.det_2x2" in ids

    spherical = solve_expression(
        r"\operatorname{jacobian}((r\sin(\theta)\cos(\phi), "
        r"r\sin(\theta)\sin(\phi), r\cos(\theta)), (r, \theta, \phi))",
        detail_level="detailed",
    )
    assert spherical.status == "solved"
    assert spherical.result is not None
    assert "r" in spherical.result.latex and "sin" in spherical.result.latex


def test_extrema_sylvester_all_classifications() -> None:
    # Saddle + min
    doc = solve_expression(r"\operatorname{extrema}(x^3 - 3x + y^2)", detail_level="detailed")
    assert doc.status == "solved"
    assert doc.result is not None
    assert "(-1, 0)" in doc.result.latex and "saddle" in doc.result.latex
    assert "(1, 0)" in doc.result.latex and "min" in doc.result.latex
    ids = _collect_rule_ids(doc.steps)
    assert "multivar.extrema.sylvester_minor" in ids
    assert "multivar.extrema.classify_saddle" in ids
    assert "multivar.extrema.classify_min" in ids

    # Max
    doc_max = solve_expression(r"\operatorname{extrema}(-x^2 - y^2)", detail_level="detailed")
    assert doc_max.status == "solved"
    assert doc_max.result is not None and "max" in doc_max.result.latex

    # Inconclusive
    doc_inc = solve_expression(r"\operatorname{extrema}(x^4 + y^4)", detail_level="detailed")
    assert doc_inc.status == "solved"
    assert doc_inc.result is not None and "inconclusive" in doc_inc.result.latex

    # Direct verifier test for 3D saddle diag(1, -1, 0)
    minors, label = classify_sylvester(sp.diag(1, -1, 0))
    assert minors == [1, -1, 0]
    assert label == "saddle"


def test_extrema_no_stationary_points() -> None:
    doc = solve_expression(r"\operatorname{extrema}(x + y + e^x)", detail_level="standard")
    assert doc.status == "solved"
    assert doc.result is not None
    assert doc.result.latex == r"\emptyset"


def test_multivar_taylor_and_verifier() -> None:
    doc = solve_expression(
        r"\operatorname{taylor}(e^{x+y}, (x, y), (0, 0), 2)",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert doc.verification_summary.all_steps_verified is True
    assert "multivar.taylor.partial_eval" in _collect_rule_ids(doc.steps)

    x, y = sp.symbols("x y", real=True)
    f = sp.exp(x + y)
    poly = 1 + x + y + x**2 / 2 + x * y + y**2 / 2
    assert verify_multivar_taylor(f, [x, y], [0, 0], 2, poly).status == "passed"
    assert verify_multivar_taylor(f, [x, y], [0, 0], 2, poly + x).status == "failed"

    # Negative check on partial, gradient, divergence, jacobian, hessian verifiers
    assert verify_partial_derivative(x**2 * y, [x], 2 * x * y, [x, y]).status == "passed"
    assert verify_partial_derivative(x**2 * y, [x], 3 * x * y, [x, y]).status == "failed"
    assert verify_gradient(x**2 + y**2, [x, y], [2 * x, 2 * y]).status == "passed"
    assert verify_divergence([x**2, y**2], [x, y], 2 * x + 2 * y).status == "passed"
    assert (
        verify_jacobian([x + y, x - y], [x, y], sp.Matrix([[1, 1], [1, -1]]), -2).status == "passed"
    )
    assert (
        verify_hessian_extrema(x**2 + y**2, [x, y], sp.Matrix([[2, 0], [0, 2]])).status == "passed"
    )
