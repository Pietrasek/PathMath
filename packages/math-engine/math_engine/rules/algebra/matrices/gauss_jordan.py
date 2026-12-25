"""Gauss-Jordan elimination to Reduced Row Echelon Form (RREF) step by step."""

from __future__ import annotations

from math_engine.ast.nodes import ExprNode, FuncCallNode, MatrixNode
from math_engine.rules.algebra.matrices._helpers import (
    extract_sympy_matrix,
    make_mat_step,
    matrix_to_ast,
    matrix_to_latex,
    passed_matrix,
    run_gauss_jordan_steps,
)
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext
from math_engine.verifier.matrix_verifier import verify_rref
from shared_schemas import VerificationResult


def _unwrap_rref_matrix(node: ExprNode) -> MatrixNode | None:
    if isinstance(node, MatrixNode) and node.delimiter != "vmatrix":
        return node
    if (
        isinstance(node, FuncCallNode)
        and node.name == "rref"
        and len(node.args) == 1
        and isinstance(node.args[0], MatrixNode)
    ):
        return node.args[0]
    return None


class MatrixGaussJordanRule(BaseRule):
    """Compute RREF via explicit elementary row operations (one step per row op)."""

    rule_id = "algebra.matrix.gauss_jordan"
    domain = "matrices"
    rule_category = "matrices"
    phase = "evaluate"
    priority = 93
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if ctx.operation not in ("rref", "gauss_jordan", "evaluate"):
            return False
        mat_node = _unwrap_rref_matrix(node)
        return mat_node is not None and extract_sympy_matrix(mat_node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        mat_node = _unwrap_rref_matrix(node)
        assert mat_node is not None
        mat = extract_sympy_matrix(mat_node, ctx)
        assert mat is not None

        rref_mat, row_steps, _pivots, _swaps = run_gauss_jordan_steps(mat, reduced=True)
        ver = verify_rref(mat, rref_mat)
        init_lx = matrix_to_latex(mat)
        final_lx = matrix_to_latex(rref_mat)

        steps = [
            make_mat_step(
                "algebra.matrix.rref_start",
                "rules.algebra.matrix.rref_start",
                {"rows": mat.rows, "cols": mat.cols},
                init_lx,
                init_lx,
                init_lx,
                verification=passed_matrix(),
            ),
            *row_steps,
            make_mat_step(
                "algebra.matrix.rref_done",
                "rules.algebra.matrix.rref_done",
                {"matrix": final_lx},
                matrix_to_latex(rref_mat),
                final_lx,
                f"\\operatorname{{rref}}(A) = {final_lx}",
                verification=ver,
            ),
        ]
        result_node = matrix_to_ast(rref_mat)
        return RuleApplication(
            after=result_node,
            explanation_key="rules.algebra.matrix.rref_done",
            explanation_params={"matrix": final_lx},
            equation_line_latex=f"\\operatorname{{rref}}(A) = {final_lx}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        mat_node = _unwrap_rref_matrix(before)
        if mat_node is None or not isinstance(after, MatrixNode):
            return passed_matrix()
        mat = extract_sympy_matrix(mat_node, ctx)
        res = extract_sympy_matrix(after, ctx)
        if mat is None or res is None:
            return VerificationResult(
                method="matrix_algebra",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_rref(mat, res)
