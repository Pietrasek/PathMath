"""Eigenvalues and eigenvectors via characteristic polynomial det(A - lambda I) = 0."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, MatrixNode, SolutionSetNode
from math_engine.rules.algebra.matrices._helpers import (
    extract_sympy_matrix,
    fmt_cell,
    make_mat_step,
    matrix_to_latex,
    passed_matrix,
    run_gauss_jordan_steps,
)
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.verifier.matrix_verifier import verify_eigenpairs
from shared_schemas import VerificationResult


def _unwrap_eigen_matrix(node: ExprNode, ctx: RuleContext) -> MatrixNode | None:
    if (
        isinstance(node, FuncCallNode)
        and node.name in ("eigen", "eigenvalues")
        and len(node.args) == 1
        and isinstance(node.args[0], MatrixNode)
    ):
        return node.args[0]
    if isinstance(node, MatrixNode) and ctx.operation == "eigenvalues":
        return node
    return None


def _compute_eigenpairs(mat: sp.Matrix) -> tuple[Any, list[tuple[Any, sp.Matrix]], sp.Symbol]:
    lam = sp.Symbol("\\lambda")
    n = mat.rows
    char_mat = mat - lam * sp.eye(n)
    char_poly = sp.expand(char_mat.det())
    eig_info = mat.eigenvects()

    # Sort eigenvalues deterministically (real first by numeric value, then string)
    def _sort_key(item: tuple[Any, int, list[sp.Matrix]]) -> tuple[int, float, str]:
        val = item[0]
        try:
            ev = complex(val.evalf())
            if abs(ev.imag) < 1e-12:
                return (0, float(ev.real), str(val))
            return (1, float(ev.real), str(val))
        except Exception:
            return (2, 0.0, str(val))

    pairs: list[tuple[Any, sp.Matrix]] = []
    for eig_val, _mult, basis in sorted(eig_info, key=_sort_key):
        for vec in basis:
            # Normalize integer-friendly vector when rational
            v_clean = sp.Matrix([sp.simplify(vec[i, 0]) for i in range(n)])
            pairs.append((sp.simplify(eig_val), v_clean))
    return (char_poly, pairs, lam)


class MatrixEigenvaluesRule(BaseRule):
    """Find eigenvalues and eigenvectors via det(A - lambda I) = 0 step by step."""

    rule_id = "algebra.matrix.eigenvalues"
    domain = "matrices"
    rule_category = "matrices"
    phase = "evaluate"
    priority = 93
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        mat_node = _unwrap_eigen_matrix(node, ctx)
        return mat_node is not None and extract_sympy_matrix(mat_node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        mat_node = _unwrap_eigen_matrix(node, ctx)
        assert mat_node is not None
        mat = extract_sympy_matrix(mat_node, ctx)
        assert mat is not None
        if mat.rows != mat.cols:
            raise DomainRuleError(
                code="NON_SQUARE_MATRIX",
                message_key="errors.matrix.non_square",
                message_params={"rows": mat.rows, "cols": mat.cols},
                detail=f"Eigenvalues require a square matrix, got {mat.rows}x{mat.cols}.",
            )

        char_poly, pairs, lam = _compute_eigenpairs(mat)
        ver = verify_eigenpairs(mat, pairs)
        n = mat.rows
        a_minus_lam = mat - lam * sp.eye(n)
        unique_lams: list[Any] = []
        for l_val, _v in pairs:
            if not any(sp.simplify(l_val - ex) == 0 for ex in unique_lams):
                unique_lams.append(l_val)

        lams_str = ", \\; ".join(
            f"\\lambda_{{{i + 1}}} = {fmt_cell(lv)}" for i, lv in enumerate(unique_lams)
        )
        steps: list[SubstepDraft] = [
            make_mat_step(
                "algebra.matrix.char_poly",
                "rules.algebra.matrix.char_poly",
                {"poly": fmt_cell(char_poly)},
                matrix_to_latex(a_minus_lam),
                f"{fmt_cell(char_poly)} = 0",
                f"\\det\\left({matrix_to_latex(a_minus_lam)}\\right) = {fmt_cell(char_poly)} = 0",
                verification=passed_matrix(),
            ),
            make_mat_step(
                "algebra.matrix.eigenvalues_roots",
                "rules.algebra.matrix.eigenvalues_roots",
                {"eigenvalues": lams_str},
                f"{fmt_cell(char_poly)} = 0",
                lams_str,
                lams_str,
                verification=passed_matrix(),
            ),
        ]

        pair_parts: list[str] = []
        for i, (lv, vec) in enumerate(pairs, start=1):
            shifted = mat - lv * sp.eye(n)
            rref_s, rref_substeps, _, _ = run_gauss_jordan_steps(shifted, reduced=True)
            v_lx = matrix_to_latex(vec)
            pair_parts.append(f"\\lambda_{{{i}}} = {fmt_cell(lv)}, \\; v_{{{i}}} = {v_lx}")
            sub_tuple = (
                *rref_substeps,
                make_mat_step(
                    "algebra.matrix.rref_done",
                    "rules.algebra.matrix.rref_done",
                    {"matrix": matrix_to_latex(rref_s)},
                    matrix_to_latex(shifted),
                    matrix_to_latex(rref_s),
                    (
                        f"\\operatorname{{rref}}(A - \\left({fmt_cell(lv)}\\right)I)"
                        f" = {matrix_to_latex(rref_s)}"
                    ),
                    granularity_min="detailed",
                ),
            )
            steps.append(
                make_mat_step(
                    "algebra.matrix.eigenvector",
                    "rules.algebra.matrix.eigenvector",
                    {"idx": i, "lam": fmt_cell(lv), "vec": v_lx},
                    matrix_to_latex(shifted),
                    v_lx,
                    f"\\lambda_{{{i}}} = {fmt_cell(lv)} \\implies v_{{{i}}} = {v_lx}",
                    substeps=sub_tuple,
                    verification=passed_matrix(),
                )
            )

        final_repr = "; \\; ".join(pair_parts)
        steps[-1] = make_mat_step(
            steps[-1].rule_id,
            steps[-1].explanation_key,
            steps[-1].explanation_params,
            steps[-1].before_latex,
            steps[-1].after_latex,
            steps[-1].equation_line_latex,
            substeps=steps[-1].substeps,
            verification=ver,
        )
        res_node = SolutionSetNode(
            variable="lambda",
            kind="set",
            latex_repr=final_repr,
            solutions=(),
        )
        return RuleApplication(
            after=res_node,
            explanation_key="rules.algebra.matrix.eigenvalues_roots",
            explanation_params={"eigenvalues": lams_str},
            equation_line_latex=final_repr,
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (after,)
        mat_node = _unwrap_eigen_matrix(before, ctx)
        if mat_node is None:
            return passed_matrix()
        mat = extract_sympy_matrix(mat_node, ctx)
        if mat is None or mat.rows != mat.cols:
            return VerificationResult(
                method="matrix_algebra",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        _, pairs, _ = _compute_eigenpairs(mat)
        return verify_eigenpairs(mat, pairs)
