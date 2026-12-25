"""Matrix determinant via Laplace cofactor expansion (1x1..4x4) and triangularization (5x5..8x8)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, MatrixNode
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
from math_engine.verifier.matrix_verifier import verify_determinant
from math_engine.verifier.symbolic_sympy import sympy_to_ast
from shared_schemas import VerificationResult


def _unwrap_det_matrix(node: ExprNode, ctx: RuleContext) -> MatrixNode | None:
    if (
        isinstance(node, FuncCallNode)
        and node.name == "det"
        and len(node.args) == 1
        and isinstance(node.args[0], MatrixNode)
    ):
        return node.args[0]
    if isinstance(node, MatrixNode) and (
        node.delimiter == "vmatrix" or ctx.operation == "determinant"
    ):
        return node
    return None


def _minor_matrix(mat: sp.Matrix, skip_row: int, skip_col: int) -> sp.Matrix:
    return mat.minor_submatrix(skip_row, skip_col)


def _best_laplace_row(mat: sp.Matrix) -> int:
    best_r = 0
    best_zeros = -1
    for r in range(mat.rows):
        zeros = sum(1 for c in range(mat.cols) if sp.simplify(mat[r, c]) == 0)
        if zeros > best_zeros:
            best_zeros = zeros
            best_r = r
    return best_r


def _laplace_eval(mat: sp.Matrix, depth: int = 0) -> tuple[Any, list[SubstepDraft]]:
    n = mat.rows
    if n == 1:
        val = sp.simplify(mat[0, 0])
        return (val, [])
    if n == 2:
        a, b = mat[0, 0], mat[0, 1]
        c, d = mat[1, 0], mat[1, 1]
        val = sp.simplify(a * d - b * c)
        eq = (
            f"\\det{matrix_to_latex(mat)} = ({fmt_cell(a)})({fmt_cell(d)}) "
            f"- ({fmt_cell(b)})({fmt_cell(c)}) = {fmt_cell(val)}"
        )
        step = make_mat_step(
            "algebra.matrix.det_2x2",
            "rules.algebra.matrix.det_2x2",
            {"val": fmt_cell(val)},
            matrix_to_latex(mat),
            fmt_cell(val),
            eq,
            granularity_min="detailed" if depth > 0 else "standard",
        )
        return (val, [step])

    row_idx = _best_laplace_row(mat)
    terms_latex: list[str] = []
    substeps: list[SubstepDraft] = []
    total = sp.Integer(0)

    for c in range(n):
        entry = sp.simplify(mat[row_idx, c])
        if entry == 0:
            continue
        sign = 1 if (row_idx + c) % 2 == 0 else -1
        minor = _minor_matrix(mat, row_idx, c)
        minor_val, minor_substeps = _laplace_eval(minor, depth + 1)
        contrib = sp.simplify(sign * entry * minor_val)
        total = sp.simplify(total + contrib)
        sign_str = "+" if sign > 0 else "-"
        terms_latex.append(
            f"{sign_str}\\left({fmt_cell(entry)}\\right)\\cdot\\left({fmt_cell(minor_val)}\\right)"
        )
        substeps.append(
            make_mat_step(
                "algebra.matrix.laplace_minor",
                "rules.algebra.matrix.laplace_minor",
                {
                    "row": row_idx + 1,
                    "col": c + 1,
                    "sign": sign_str,
                    "entry": fmt_cell(entry),
                    "minor_det": fmt_cell(minor_val),
                },
                matrix_to_latex(minor),
                fmt_cell(minor_val),
                f"{sign_str}({fmt_cell(entry)})\\det{matrix_to_latex(minor)} = {fmt_cell(contrib)}",
                granularity_min="detailed",
                substeps=tuple(minor_substeps),
            )
        )

    expr_sum = " ".join(terms_latex).lstrip("+ ") if terms_latex else "0"
    eq = f"\\det(A) = {expr_sum} = {fmt_cell(total)}"
    step = make_mat_step(
        "algebra.matrix.det_laplace",
        "rules.algebra.matrix.det_laplace",
        {"row": row_idx + 1, "val": fmt_cell(total)},
        matrix_to_latex(mat),
        fmt_cell(total),
        eq,
        granularity_min="detailed" if depth > 0 else "standard",
        substeps=tuple(substeps),
    )
    return (total, [step])


class MatrixDeterminantRule(BaseRule):
    """Compute matrix determinant via Laplace expansion (<=4x4) or row reduction (>=5x5)."""

    rule_id = "algebra.matrix.determinant_laplace"
    domain = "matrices"
    rule_category = "matrices"
    phase = "evaluate"
    priority = 94
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        mat_node = _unwrap_det_matrix(node, ctx)
        return mat_node is not None and extract_sympy_matrix(mat_node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        mat_node = _unwrap_det_matrix(node, ctx)
        assert mat_node is not None
        mat = extract_sympy_matrix(mat_node, ctx)
        assert mat is not None
        if mat.rows != mat.cols:
            raise DomainRuleError(
                code="NON_SQUARE_MATRIX",
                message_key="errors.matrix.non_square",
                message_params={"rows": mat.rows, "cols": mat.cols},
                detail=f"Determinant requires a square matrix, got {mat.rows}x{mat.cols}.",
            )

        if mat.rows <= 4:
            det_val, det_steps = _laplace_eval(mat)
            if not det_steps:
                det_steps = [
                    make_mat_step(
                        "algebra.matrix.det_2x2",
                        "rules.algebra.matrix.det_2x2",
                        {"val": fmt_cell(det_val)},
                        matrix_to_latex(mat),
                        fmt_cell(det_val),
                        f"\\det{matrix_to_latex(mat)} = {fmt_cell(det_val)}",
                    )
                ]
            ver = verify_determinant(mat, det_val)
            det_steps[-1] = make_mat_step(
                det_steps[-1].rule_id,
                det_steps[-1].explanation_key,
                det_steps[-1].explanation_params,
                det_steps[-1].before_latex,
                det_steps[-1].after_latex,
                det_steps[-1].equation_line_latex,
                verification=ver,
                substeps=det_steps[-1].substeps,
            )
            steps = tuple(det_steps)
        else:
            upper_mat, row_steps, _pivots, swaps = run_gauss_jordan_steps(mat, reduced=False)
            diag_vals = [sp.simplify(upper_mat[i, i]) for i in range(mat.rows)]
            sign = -1 if swaps % 2 == 1 else 1
            det_val = sp.simplify(sign * sp.prod(diag_vals))
            ver = verify_determinant(mat, det_val)
            diag_str = " \\cdot ".join(f"({fmt_cell(d)})" for d in diag_vals)
            sign_prefix = "-" if sign < 0 else ""
            steps = (
                make_mat_step(
                    "algebra.matrix.rref_start",
                    "rules.algebra.matrix.rref_start",
                    {"rows": mat.rows, "cols": mat.cols},
                    matrix_to_latex(mat),
                    matrix_to_latex(mat),
                    matrix_to_latex(mat),
                    verification=passed_matrix(),
                ),
                *row_steps,
                make_mat_step(
                    "algebra.matrix.det_triangular",
                    "rules.algebra.matrix.det_triangular",
                    {"swaps": swaps, "val": fmt_cell(det_val)},
                    matrix_to_latex(upper_mat),
                    fmt_cell(det_val),
                    f"\\det(A) = {sign_prefix}{diag_str} = {fmt_cell(det_val)}",
                    verification=ver,
                ),
            )

        res_ast = sympy_to_ast(det_val)
        assert res_ast is not None
        return RuleApplication(
            after=res_ast,
            explanation_key="rules.algebra.matrix.det_laplace",
            explanation_params={"row": 1, "val": fmt_cell(det_val)},
            equation_line_latex=steps[-1].equation_line_latex,
            steps_override=steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        mat_node = _unwrap_det_matrix(before, ctx)
        if mat_node is None:
            return passed_matrix()
        mat = extract_sympy_matrix(mat_node, ctx)
        if mat is None:
            return passed_matrix()
        from math_engine.verifier.symbolic_sympy import ast_to_sympy

        val = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if val is None:
            return VerificationResult(
                method="matrix_algebra",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_determinant(mat, val)
