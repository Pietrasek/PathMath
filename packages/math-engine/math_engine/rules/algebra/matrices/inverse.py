"""Matrix inverse via Gauss-Jordan elimination on augmented matrix [A | I]."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.nodes import (
    BinaryOpNode,
    ExprNode,
    FuncCallNode,
    MatrixNode,
    NumberNode,
    UnaryOpNode,
)
from math_engine.rules.algebra.matrices._helpers import (
    extract_sympy_matrix,
    make_mat_step,
    matrix_to_ast,
    matrix_to_latex,
    passed_matrix,
    run_gauss_jordan_steps,
)
from math_engine.rules.base import BaseRule, DomainRuleError, RuleApplication, RuleContext
from math_engine.verifier.matrix_verifier import verify_matrix_inverse
from shared_schemas import VerificationResult


def _unwrap_inverse_matrix(node: ExprNode, ctx: RuleContext) -> MatrixNode | None:
    if (
        isinstance(node, FuncCallNode)
        and node.name == "inv"
        and len(node.args) == 1
        and isinstance(node.args[0], MatrixNode)
    ):
        return node.args[0]
    if (
        isinstance(node, BinaryOpNode)
        and node.op == "^"
        and isinstance(node.left, MatrixNode)
        and isinstance(node.right, UnaryOpNode)
        and node.right.op == "-"
        and isinstance(node.right.operand, NumberNode)
        and node.right.operand.value == "1"
    ):
        return node.left
    if isinstance(node, MatrixNode) and ctx.operation == "inverse":
        return node
    return None


class MatrixInverseRule(BaseRule):
    """Compute A^{-1} step by step via Gauss-Jordan on [A | I]."""

    rule_id = "algebra.matrix.inverse"
    domain = "matrices"
    rule_category = "matrices"
    phase = "evaluate"
    priority = 94
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        mat_node = _unwrap_inverse_matrix(node, ctx)
        return mat_node is not None and extract_sympy_matrix(mat_node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        mat_node = _unwrap_inverse_matrix(node, ctx)
        assert mat_node is not None
        mat = extract_sympy_matrix(mat_node, ctx)
        assert mat is not None
        if mat.rows != mat.cols:
            raise DomainRuleError(
                code="NON_SQUARE_MATRIX",
                message_key="errors.matrix.non_square",
                message_params={"rows": mat.rows, "cols": mat.cols},
                detail=f"Matrix inverse requires a square matrix, got {mat.rows}x{mat.cols}.",
            )

        n = mat.rows
        augmented = mat.row_join(sp.eye(n))
        init_aug_lx = matrix_to_latex(augmented, split_col=n)
        reduced, row_steps, pivots, _swaps = run_gauss_jordan_steps(
            augmented, pivot_cols_limit=n, split_col=n, reduced=True
        )
        steps = [
            make_mat_step(
                "algebra.matrix.inverse_augment",
                "rules.algebra.matrix.inverse_augment",
                {"n": n},
                matrix_to_latex(mat),
                init_aug_lx,
                f"[A \\mid I_{{{n}}}] = {init_aug_lx}",
                verification=passed_matrix(),
            ),
            *row_steps,
        ]

        if len(pivots) < n or sp.simplify(mat.det()) == 0:
            raise DomainRuleError(
                code="SINGULAR_MATRIX",
                message_key="errors.matrix.singular",
                message_params={"n": n},
                detail="Matrix is singular (det(A) = 0); inverse does not exist.",
                steps=tuple(steps),
            )

        inv_mat = reduced[:, n:]
        ver = verify_matrix_inverse(mat, inv_mat)
        inv_lx = matrix_to_latex(inv_mat)
        steps.append(
            make_mat_step(
                "algebra.matrix.inverse_extract",
                "rules.algebra.matrix.inverse_extract",
                {"matrix": inv_lx},
                matrix_to_latex(reduced, split_col=n),
                inv_lx,
                f"A^{{-1}} = {inv_lx}",
                verification=ver,
            )
        )
        return RuleApplication(
            after=matrix_to_ast(inv_mat),
            explanation_key="rules.algebra.matrix.inverse_extract",
            explanation_params={"matrix": inv_lx},
            equation_line_latex=f"A^{{-1}} = {inv_lx}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        mat_node = _unwrap_inverse_matrix(before, ctx)
        if mat_node is None or not isinstance(after, MatrixNode):
            return passed_matrix()
        mat = extract_sympy_matrix(mat_node, ctx)
        inv_mat = extract_sympy_matrix(after, ctx)
        if mat is None or inv_mat is None:
            return VerificationResult(
                method="matrix_algebra",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_matrix_inverse(mat, inv_mat)
