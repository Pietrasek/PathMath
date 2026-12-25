"""Sprint 04 matrices and linear systems rule pack."""

from math_engine.rules.algebra.matrices.determinant_laplace import MatrixDeterminantRule
from math_engine.rules.algebra.matrices.eigenvalues import MatrixEigenvaluesRule
from math_engine.rules.algebra.matrices.gauss_jordan import MatrixGaussJordanRule
from math_engine.rules.algebra.matrices.inverse import MatrixInverseRule
from math_engine.rules.algebra.matrices.linear_system import LinearSystemRule
from math_engine.rules.base import BaseRule


def build_matrix_rules() -> list[BaseRule]:
    return [
        LinearSystemRule(),
        MatrixDeterminantRule(),
        MatrixInverseRule(),
        MatrixGaussJordanRule(),
        MatrixEigenvaluesRule(),
    ]


__all__ = ["build_matrix_rules"]
