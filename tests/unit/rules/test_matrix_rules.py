"""Unit tests for Sprint 04 matrix rules, linear systems, verifier, and 8x8 limit."""

from __future__ import annotations

import sympy as sp

from math_engine import solve_expression
from math_engine.verifier.matrix_verifier import (
    verify_eigenpairs,
    verify_linear_system,
    verify_matrix_inverse,
)
from shared_schemas import StepNode


def _collect_rules(steps: list[StepNode]) -> set[str]:
    out: set[str] = set()
    for s in steps:
        out.add(s.rule_id)
        out.update(_collect_rules(s.substeps))
    return out


def test_gauss_jordan_emits_row_operations() -> None:
    doc = solve_expression(
        r"\begin{bmatrix} 1 & 2 \\ 3 & 4 \end{bmatrix}",
        module="matrices",
        operation="rref",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    rules = _collect_rules(doc.steps)
    assert "algebra.matrix.row_add" in rules
    assert "algebra.matrix.rref_done" in rules
    assert "matrix_algebra" in doc.verification_summary.methods_used


def test_determinant_laplace_3x3_and_non_square_error() -> None:
    doc = solve_expression(
        r"\det\begin{bmatrix} 2 & 1 & 3 \\ 0 & 4 & 1 \\ 5 & 2 & 0 \end{bmatrix}",
        module="matrices",
        operation="determinant",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert doc.result is not None and doc.result.latex == "-59"
    assert "algebra.matrix.laplace_minor" in _collect_rules(doc.steps)

    bad = solve_expression(
        r"\det\begin{bmatrix} 1 & 2 & 3 \\ 4 & 5 & 6 \end{bmatrix}",
        module="matrices",
        operation="determinant",
    )
    assert bad.status == "domain_error"
    assert bad.diagnostics.error is not None
    assert bad.diagnostics.error.code == "NON_SQUARE_MATRIX"


def test_matrix_inverse_and_singular_domain_error() -> None:
    doc = solve_expression(
        r"\begin{bmatrix} 4 & 7 \\ 2 & 6 \end{bmatrix}^{-1}",
        module="matrices",
        operation="inverse",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert "algebra.matrix.inverse_augment" in _collect_rules(doc.steps)
    assert "algebra.matrix.inverse_extract" in _collect_rules(doc.steps)

    sing = solve_expression(
        r"\begin{bmatrix} 1 & 2 \\ 2 & 4 \end{bmatrix}^{-1}",
        module="matrices",
        operation="inverse",
        detail_level="detailed",
    )
    assert sing.status == "domain_error"
    assert sing.diagnostics.error is not None
    assert sing.diagnostics.error.code == "SINGULAR_MATRIX"
    assert len(sing.steps) >= 2


def test_eigenvalues_and_eigenvectors() -> None:
    doc = solve_expression(
        r"\operatorname{eigen}\begin{bmatrix} 4 & 1 \\ 2 & 3 \end{bmatrix}",
        module="matrices",
        operation="eigenvalues",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    rules = _collect_rules(doc.steps)
    assert "algebra.matrix.char_poly" in rules
    assert "algebra.matrix.eigenvalues_roots" in rules
    assert "algebra.matrix.eigenvector" in rules


def test_linear_systems_unique_inconsistent_parametric() -> None:
    u = solve_expression(r"2x + y = 5; x - y = 1", module="matrices", operation="linear_system")
    assert u.status == "solved" and u.result is not None and "x = 2" in u.result.latex

    inc = solve_expression(r"x + y = 1; 2x + 2y = 5", module="matrices", operation="linear_system")
    assert inc.status == "solved" and inc.result is not None and inc.result.latex == r"\emptyset"

    par = solve_expression(r"x + 2y = 3; 2x + 4y = 6", module="matrices", operation="linear_system")
    assert par.status == "solved" and par.result is not None and "t" in par.result.latex


def test_matrix_size_limit_rejects_9x9() -> None:
    oversized = r"\begin{bmatrix} 1 & 2 & 3 & 4 & 5 & 6 & 7 & 8 & 9 \end{bmatrix}"
    doc = solve_expression(oversized, module="matrices", operation="rref")
    assert doc.status == "parse_error"
    assert doc.diagnostics.error is not None
    assert doc.diagnostics.error.code == "MAX_MATRIX_SIZE_EXCEEDED"


def test_linear_system_rejects_9_variables() -> None:
    eq = " + ".join(f"x_{i}" for i in range(1, 10)) + " = 1"
    sys_latex = "; ".join([eq, eq])
    doc = solve_expression(sys_latex, module="matrices", operation="linear_system")
    assert doc.status == "parse_error"
    assert doc.diagnostics.error is not None
    assert doc.diagnostics.error.code == "MAX_MATRIX_SIZE_EXCEEDED"


def test_matrix_verifier_checks_inverse_eigen_and_system() -> None:
    a = sp.Matrix([[4, 7], [2, 6]])
    assert verify_matrix_inverse(a, a.inv()).status == "passed"
    assert verify_matrix_inverse(a, sp.eye(2)).status == "failed"

    m = sp.Matrix([[4, 1], [2, 3]])
    assert (
        verify_eigenpairs(m, [(2, sp.Matrix([-1, 2])), (5, sp.Matrix([1, 1]))]).status == "passed"
    )
    assert verify_eigenpairs(m, [(2, sp.Matrix([1, 0]))]).status == "failed"

    a_sys = sp.Matrix([[2, 1], [1, -1]])
    b_sys = sp.Matrix([5, 1])
    assert verify_linear_system(a_sys, b_sys, "unique", sp.Matrix([2, 1])).status == "passed"
    assert verify_linear_system(a_sys, b_sys, "unique", sp.Matrix([0, 0])).status == "failed"
