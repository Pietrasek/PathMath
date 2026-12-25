"""Linear system solver Ax = b via Gauss-Jordan elimination on [A | b]."""

from __future__ import annotations

from typing import Any, Literal

import sympy as sp

from math_engine.ast.nodes import ExprNode, MatrixNode, SolutionSetNode, SystemNode
from math_engine.parser.security_guard import SecurityGuardError
from math_engine.rules.algebra.matrices._helpers import (
    extract_sympy_matrix,
    fmt_cell,
    make_mat_step,
    matrix_to_latex,
    passed_matrix,
    run_gauss_jordan_steps,
)
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.verifier.matrix_verifier import verify_linear_system
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult

MAX_MATRIX_SIZE = 8


def _extract_linear_system(
    node: ExprNode, ctx: RuleContext
) -> tuple[sp.Matrix, sp.Matrix, list[str]] | None:
    """Return (A, b, var_names) from SystemNode or augmented MatrixNode (when linear_system op)."""
    if isinstance(node, MatrixNode) and ctx.operation == "linear_system":
        aug = extract_sympy_matrix(node, ctx)
        if aug is None or aug.cols < 2:
            return None
        n_vars = aug.cols - 1
        var_names = [f"x_{i + 1}" for i in range(n_vars)]
        return (aug[:, :-1], aug[:, -1:], var_names)

    if not isinstance(node, SystemNode) or not node.equations:
        return None
    if any(eq.relation != "=" for eq in node.equations):
        return None

    eqs_sp: list[Any] = []
    all_syms: set[sp.Symbol] = set()
    for eq in node.equations:
        lhs = ast_to_sympy(eq.lhs, ctx.assumptions, ctx.conventions)
        rhs = ast_to_sympy(eq.rhs, ctx.assumptions, ctx.conventions)
        if lhs is None or rhs is None:
            return None
        if lhs.has(sp.Derivative, sp.Integral, sp.Limit) or rhs.has(
            sp.Derivative, sp.Integral, sp.Limit
        ):
            return None
        diff = sp.expand(lhs - rhs)
        eqs_sp.append(diff)
        all_syms.update(diff.free_symbols)

    if not all_syms:
        return None
    ordered_syms = sorted(all_syms, key=lambda s: s.name)
    if len(eqs_sp) > MAX_MATRIX_SIZE or len(ordered_syms) > MAX_MATRIX_SIZE:
        raise SecurityGuardError(
            code="MAX_MATRIX_SIZE_EXCEEDED",
            message_key="errors.security.limit_exceeded",
            message_params={"limit_name": "max_matrix_size", "max_value": MAX_MATRIX_SIZE},
            detail=(
                f"Linear system size {len(eqs_sp)}x{len(ordered_syms)} exceeds {MAX_MATRIX_SIZE}."
            ),
        )

    for expr in eqs_sp:
        for sym in ordered_syms:
            if not expr.is_polynomial(sym):
                return None
        if sp.Poly(expr, *ordered_syms).total_degree() > 1:
            return None

    a_mat, b_vec = sp.linear_eq_to_matrix(eqs_sp, ordered_syms)
    return (a_mat, b_vec, [s.name for s in ordered_syms])


def _classify_and_solve(
    a_mat: sp.Matrix,
    b_vec: sp.Matrix,
    var_names: list[str],
    reduced: sp.Matrix,
    pivot_cols: list[int],
) -> tuple[Literal["unique", "parametric", "inconsistent"], sp.Matrix | None, str]:
    n_vars = a_mat.cols
    n_rows = a_mat.rows
    # Check inconsistent row [0 ... 0 | c] with c != 0
    for r in range(n_rows):
        if all(sp.simplify(reduced[r, c]) == 0 for c in range(n_vars)) and (
            sp.simplify(reduced[r, n_vars]) != 0
        ):
            return ("inconsistent", None, "\\emptyset")

    if len(pivot_cols) == n_vars:
        sol_vals: list[Any] = [sp.Integer(0)] * n_vars
        for r, pcol in enumerate(pivot_cols):
            sol_vals[pcol] = sp.simplify(reduced[r, n_vars])
        sol_vec = sp.Matrix(sol_vals)
        sol_lx = ", \\; ".join(f"{var_names[i]} = {fmt_cell(sol_vals[i])}" for i in range(n_vars))
        return ("unique", sol_vec, sol_lx)

    # Parametric solution (infinitely many solutions)
    free_cols = [c for c in range(n_vars) if c not in pivot_cols]
    param_syms = (
        [sp.Symbol("t")]
        if len(free_cols) == 1
        else [sp.Symbol(f"t_{i + 1}") for i in range(len(free_cols))]
    )
    sol_vals = [sp.Integer(0)] * n_vars
    for c_idx, p_sym in zip(free_cols, param_syms, strict=True):
        sol_vals[c_idx] = p_sym
    for r, pcol in enumerate(pivot_cols):
        expr = reduced[r, n_vars]
        for c_idx, p_sym in zip(free_cols, param_syms, strict=True):
            expr = expr - reduced[r, c_idx] * p_sym
        sol_vals[pcol] = sp.simplify(expr)
    sol_vec = sp.Matrix(sol_vals)
    parts = [f"{var_names[i]} = {fmt_cell(sol_vals[i])}" for i in range(n_vars)]
    params_str = ", ".join(fmt_cell(p) for p in param_syms)
    sol_lx = ", \\; ".join(parts) + f", \\; {params_str} \\in \\mathbb{{R}}"
    return ("parametric", sol_vec, sol_lx)


class LinearSystemRule(BaseRule):
    """Solve linear equation systems Ax = b via Gauss-Jordan elimination."""

    rule_id = "algebra.matrix.linear_system"
    domain = "matrices"
    rule_category = "matrices"
    phase = "evaluate"
    priority = 95
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if isinstance(node, SystemNode):
            return _extract_linear_system(node, ctx) is not None
        if isinstance(node, MatrixNode) and ctx.operation == "linear_system":
            return _extract_linear_system(node, ctx) is not None
        return False

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        extracted = _extract_linear_system(node, ctx)
        assert extracted is not None
        a_mat, b_vec, var_names = extracted
        n_vars = a_mat.cols
        aug = a_mat.row_join(b_vec)
        init_lx = matrix_to_latex(aug, split_col=n_vars)

        reduced, row_steps, pivots, _swaps = run_gauss_jordan_steps(
            aug, pivot_cols_limit=n_vars, split_col=n_vars, reduced=True
        )
        kind, sol_vec, sol_lx = _classify_and_solve(a_mat, b_vec, var_names, reduced, pivots)
        ver = verify_linear_system(a_mat, b_vec, kind, sol_vec)

        concl_rule = {
            "unique": "algebra.matrix.system_unique",
            "parametric": "algebra.matrix.system_parametric",
            "inconsistent": "algebra.matrix.system_inconsistent",
        }[kind]
        concl_key = f"rules.{concl_rule}"

        steps: list[SubstepDraft] = [
            make_mat_step(
                "algebra.matrix.system_augment",
                "rules.algebra.matrix.system_augment",
                {"vars": ", ".join(var_names)},
                init_lx,
                init_lx,
                f"[A \\mid b] = {init_lx}",
                verification=passed_matrix(),
            ),
            *row_steps,
            make_mat_step(
                concl_rule,
                concl_key,
                {"solution": sol_lx},
                matrix_to_latex(reduced, split_col=n_vars),
                sol_lx,
                sol_lx,
                verification=ver,
            ),
        ]

        sol_node = SolutionSetNode(
            variable=var_names[0],
            kind="empty" if kind == "inconsistent" else "set",
            latex_repr=sol_lx,
            solutions=(),
        )
        return RuleApplication(
            after=sol_node,
            explanation_key=concl_key,
            explanation_params={"solution": sol_lx},
            equation_line_latex=sol_lx,
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (after,)
        extracted = _extract_linear_system(before, ctx)
        if extracted is None:
            return passed_matrix()
        a_mat, b_vec, var_names = extracted
        aug = a_mat.row_join(b_vec)
        reduced, _, pivots, _ = run_gauss_jordan_steps(
            aug, pivot_cols_limit=a_mat.cols, split_col=a_mat.cols, reduced=True
        )
        kind, sol_vec, _ = _classify_and_solve(a_mat, b_vec, var_names, reduced, pivots)
        return verify_linear_system(a_mat, b_vec, kind, sol_vec)
