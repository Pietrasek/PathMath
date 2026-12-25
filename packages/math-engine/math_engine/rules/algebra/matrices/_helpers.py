"""Shared helpers for deterministic step-by-step matrix and linear system rules."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, MatrixNode
from math_engine.rules.base import RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import DetailLevel, VerificationResult


def passed_matrix() -> VerificationResult:
    return VerificationResult(
        method="matrix_algebra",
        status="passed",
        numeric_max_error=0.0,
        dimensional_ok=None,
    )


def fmt_cell(val: Any) -> str:
    return str(sp.latex(sp.nsimplify(val) if isinstance(val, float) else sp.simplify(val)))


def matrix_to_latex(mat: sp.MatrixBase, *, split_col: int | None = None) -> str:
    """Render a SymPy matrix as bmatrix or augmented array [A | B]."""
    if split_col is None or split_col <= 0 or split_col >= mat.cols:
        rows_str = " \\\\ ".join(
            " & ".join(fmt_cell(mat[r, c]) for c in range(mat.cols)) for r in range(mat.rows)
        )
        return f"\\begin{{bmatrix}} {rows_str} \\end{{bmatrix}}"

    col_spec = "c" * split_col + "|" + "c" * (mat.cols - split_col)
    rows_str = " \\\\ ".join(
        " & ".join(fmt_cell(mat[r, c]) for c in range(mat.cols)) for r in range(mat.rows)
    )
    return f"\\left[\\begin{{array}}{{{col_spec}}} {rows_str} \\end{{array}}\\right]"


def matrix_to_ast(mat: sp.MatrixBase) -> MatrixNode:
    rows: list[tuple[ExprNode, ...]] = []
    for r in range(mat.rows):
        row: list[ExprNode] = []
        for c in range(mat.cols):
            cell_ast = sympy_to_ast(sp.simplify(mat[r, c]))
            assert cell_ast is not None
            row.append(cell_ast)
        rows.append(tuple(row))
    return MatrixNode(rows=tuple(rows), delimiter="bmatrix")


def extract_sympy_matrix(node: MatrixNode, ctx: RuleContext) -> sp.Matrix | None:
    """Convert MatrixNode to exact SymPy Matrix; returns None if any cell fails."""
    if not node.rows:
        return None
    width = len(node.rows[0])
    if width == 0 or any(len(row) != width for row in node.rows):
        return None
    rows_sp: list[list[Any]] = []
    for row in node.rows:
        row_sp: list[Any] = []
        for cell in row:
            val = ast_to_sympy(cell, ctx.assumptions, ctx.conventions)
            if val is None:
                return None
            row_sp.append(sp.simplify(val))
        rows_sp.append(row_sp)
    return sp.Matrix(rows_sp)


def make_mat_step(
    rule_id: str,
    explanation_key: str,
    explanation_params: dict[str, Any],
    before_latex: str,
    after_latex: str,
    equation_line_latex: str,
    *,
    granularity_min: DetailLevel = "standard",
    verification: VerificationResult | None = None,
    substeps: tuple[SubstepDraft, ...] = (),
) -> SubstepDraft:
    return SubstepDraft(
        rule_id=rule_id,
        rule_category="matrices",
        granularity_min=granularity_min,
        explanation_key=explanation_key,
        explanation_params=explanation_params,
        before_latex=before_latex,
        after_latex=after_latex,
        equation_line_latex=equation_line_latex,
        verification=verification or passed_matrix(),
        substeps=substeps,
    )


def _format_row_add_op(target_idx: int, pivot_idx: int, factor: Any) -> str:
    """Format R_i <- R_i - k R_j (or + |k| R_j when factor < 0) cleanly."""
    neg_f = sp.simplify(-factor)
    if factor.is_real and factor > 0:
        f_str = "" if factor == 1 else f"{fmt_cell(factor)}"
        return f"R_{{{target_idx}}} \\leftarrow R_{{{target_idx}}} - {f_str}R_{{{pivot_idx}}}"
    if factor.is_real and factor < 0:
        f_str = "" if neg_f == 1 else f"{fmt_cell(neg_f)}"
        return f"R_{{{target_idx}}} \\leftarrow R_{{{target_idx}}} + {f_str}R_{{{pivot_idx}}}"
    return (
        f"R_{{{target_idx}}} \\leftarrow R_{{{target_idx}}} "
        f"- \\left({fmt_cell(factor)}\\right)R_{{{pivot_idx}}}"
    )


def run_gauss_jordan_steps(
    matrix: sp.Matrix,
    *,
    pivot_cols_limit: int | None = None,
    split_col: int | None = None,
    reduced: bool = True,
) -> tuple[sp.Matrix, list[SubstepDraft], list[int], int]:
    """Perform exact Gauss-Jordan (or REF), returning (mat, steps, pivot_cols, swap_count)."""
    work = matrix.copy()
    rows, cols = work.rows, work.cols
    col_limit = cols if pivot_cols_limit is None else min(cols, pivot_cols_limit)
    steps: list[SubstepDraft] = []
    pivot_cols: list[int] = []
    swaps = 0
    r = 0

    for c in range(col_limit):
        if r >= rows:
            break
        pivot_row = None
        for rr in range(r, rows):
            if sp.simplify(work[rr, c]) != 0:
                pivot_row = rr
                break
        if pivot_row is None:
            continue

        if pivot_row != r:
            before_lx = matrix_to_latex(work, split_col=split_col)
            work.row_swap(r, pivot_row)
            swaps += 1
            after_lx = matrix_to_latex(work, split_col=split_col)
            op_str = f"R_{{{r + 1}}} \\leftrightarrow R_{{{pivot_row + 1}}}"
            steps.append(
                make_mat_step(
                    "algebra.matrix.row_swap",
                    "rules.algebra.matrix.row_swap",
                    {"r1": r + 1, "r2": pivot_row + 1},
                    before_lx,
                    after_lx,
                    f"{op_str}: \\; {after_lx}",
                )
            )

        pivot_val = sp.simplify(work[r, c])
        if reduced and pivot_val != 1:
            before_lx = matrix_to_latex(work, split_col=split_col)
            scale = sp.simplify(1 / pivot_val)
            for j in range(cols):
                work[r, j] = sp.simplify(work[r, j] * scale)
            after_lx = matrix_to_latex(work, split_col=split_col)
            op_str = f"R_{{{r + 1}}} \\leftarrow \\left({fmt_cell(scale)}\\right)R_{{{r + 1}}}"
            steps.append(
                make_mat_step(
                    "algebra.matrix.row_scale",
                    "rules.algebra.matrix.row_scale",
                    {"row": r + 1, "factor": fmt_cell(scale)},
                    before_lx,
                    after_lx,
                    f"{op_str}: \\; {after_lx}",
                )
            )

        target_rows = range(rows) if reduced else range(r + 1, rows)
        for rr in target_rows:
            if rr == r:
                continue
            entry = sp.simplify(work[rr, c])
            if entry == 0:
                continue
            before_lx = matrix_to_latex(work, split_col=split_col)
            factor = entry if reduced else sp.simplify(entry / sp.simplify(work[r, c]))
            for j in range(cols):
                work[rr, j] = sp.simplify(work[rr, j] - factor * work[r, j])
            after_lx = matrix_to_latex(work, split_col=split_col)
            op_str = _format_row_add_op(rr + 1, r + 1, factor)
            steps.append(
                make_mat_step(
                    "algebra.matrix.row_add",
                    "rules.algebra.matrix.row_add",
                    {
                        "target": rr + 1,
                        "pivot": r + 1,
                        "factor": fmt_cell(factor),
                        "op": op_str,
                    },
                    before_lx,
                    after_lx,
                    f"{op_str}: \\; {after_lx}",
                )
            )

        pivot_cols.append(c)
        r += 1

    return (work, steps, pivot_cols, swaps)
