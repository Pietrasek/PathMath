"""Independent algebraic verifier for matrices and linear systems."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal

import sympy as sp

from shared_schemas import VerificationResult


def _matrices_equal(lhs: sp.MatrixBase, rhs: sp.MatrixBase) -> bool:
    if lhs.shape != rhs.shape:
        return False
    for r in range(lhs.rows):
        for c in range(lhs.cols):
            if sp.simplify(lhs[r, c] - rhs[r, c]) != 0:
                return False
    return True


def verify_rref(matrix: sp.MatrixBase, rref_candidate: sp.MatrixBase) -> VerificationResult:
    """Verify rref_candidate matches the exact SymPy RREF of matrix."""
    try:
        expected, _ = matrix.rref()
        ok = _matrices_equal(expected, rref_candidate)
        return VerificationResult(
            method="matrix_algebra",
            status="passed" if ok else "failed",
            numeric_max_error=0.0 if ok else None,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="matrix_algebra",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )


def verify_determinant(matrix: sp.MatrixBase, det_candidate: Any) -> VerificationResult:
    """Verify det_candidate == matrix.det() symbolically."""
    try:
        ok = bool(sp.simplify(matrix.det() - det_candidate) == 0)
        return VerificationResult(
            method="matrix_algebra",
            status="passed" if ok else "failed",
            numeric_max_error=0.0 if ok else None,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="matrix_algebra",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )


def verify_matrix_inverse(
    matrix: sp.MatrixBase, inv_candidate: sp.MatrixBase
) -> VerificationResult:
    """Verify A * A^{-1} = I and A^{-1} * A = I."""
    try:
        if matrix.rows != matrix.cols or inv_candidate.shape != matrix.shape:
            return VerificationResult(
                method="matrix_algebra",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        ident = sp.eye(matrix.rows)
        ok = _matrices_equal(matrix * inv_candidate, ident) and _matrices_equal(
            inv_candidate * matrix, ident
        )
        return VerificationResult(
            method="matrix_algebra",
            status="passed" if ok else "failed",
            numeric_max_error=0.0 if ok else None,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="matrix_algebra",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )


def verify_eigenpairs(
    matrix: sp.MatrixBase,
    eigenpairs: Sequence[tuple[Any, sp.MatrixBase]],
) -> VerificationResult:
    """Verify det(A - lambda I) = 0, v != 0, and A*v = lambda*v for every eigenpair."""
    try:
        if not eigenpairs or matrix.rows != matrix.cols:
            return VerificationResult(
                method="matrix_algebra",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        n = matrix.rows
        ident = sp.eye(n)
        for lam, vec in eigenpairs:
            if vec.rows != n or vec.cols != 1:
                return VerificationResult(
                    method="matrix_algebra",
                    status="failed",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )
            if all(sp.simplify(vec[i, 0]) == 0 for i in range(n)):
                return VerificationResult(
                    method="matrix_algebra",
                    status="failed",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )
            char_det = (matrix - lam * ident).det()
            if sp.simplify(char_det) != 0:
                return VerificationResult(
                    method="matrix_algebra",
                    status="failed",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )
            if not _matrices_equal(matrix * vec, lam * vec):
                return VerificationResult(
                    method="matrix_algebra",
                    status="failed",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )
        return VerificationResult(
            method="matrix_algebra",
            status="passed",
            numeric_max_error=0.0,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="matrix_algebra",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )


def verify_linear_system(
    coeff_matrix: sp.MatrixBase,
    rhs_vector: sp.MatrixBase,
    kind: Literal["unique", "parametric", "inconsistent"],
    solution_vector: sp.MatrixBase | None = None,
) -> VerificationResult:
    """Verify linear system outcome against rank theorem and Ax = b substitution."""
    try:
        aug = coeff_matrix.row_join(rhs_vector)
        rank_a = int(coeff_matrix.rank())
        rank_aug = int(aug.rank())
        n_vars = coeff_matrix.cols
        if kind == "inconsistent":
            ok = rank_a < rank_aug
        elif kind == "unique":
            ok = (
                rank_a == rank_aug == n_vars
                and solution_vector is not None
                and _matrices_equal(coeff_matrix * solution_vector, rhs_vector)
            )
        else:
            ok = (
                rank_a == rank_aug < n_vars
                and solution_vector is not None
                and _matrices_equal(coeff_matrix * solution_vector, rhs_vector)
            )
        return VerificationResult(
            method="matrix_algebra",
            status="passed" if ok else "failed",
            numeric_max_error=0.0 if ok else None,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="matrix_algebra",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
