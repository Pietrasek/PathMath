"""Step-by-step Jacobian matrix and determinant rule reusing Sprint 04 Laplace expansion."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, MatrixNode, VectorTupleNode
from math_engine.rules.algebra.matrices._helpers import matrix_to_ast, matrix_to_latex
from math_engine.rules.algebra.matrices.determinant_laplace import _laplace_eval
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.multivar._helpers import (
    extract_var_name,
    fmt_sp,
    infer_canonical_vars,
    make_mv_step,
    make_sym_map,
    passed_multivar,
)
from math_engine.verifier.multivar_verifier import verify_jacobian, verify_partial_derivative
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _unwrap_jacobian(node: ExprNode, ctx: RuleContext) -> tuple[list[Any], list[str] | None] | None:
    if not isinstance(node, FuncCallNode) or node.name not in ("jacobian", "jac"):
        return None
    if not node.args:
        return None
    # Form 1: jacobian((f1, f2, ...), (u, v, ...))
    if (
        len(node.args) == 2
        and isinstance(node.args[0], VectorTupleNode)
        and isinstance(node.args[1], VectorTupleNode)
    ):
        funcs = [ast_to_sympy(f, ctx.assumptions, ctx.conventions) for f in node.args[0].components]
        vnames = [extract_var_name(v) for v in node.args[1].components]
        if any(f is None for f in funcs) or any(v is None for v in vnames):
            return None
        return (funcs, [v for v in vnames if v is not None])
    # Form 2: jacobian((f1, f2, ...))
    if len(node.args) == 1 and isinstance(node.args[0], VectorTupleNode):
        funcs = [ast_to_sympy(f, ctx.assumptions, ctx.conventions) for f in node.args[0].components]
        if any(f is None for f in funcs):
            return None
        return (funcs, None)
    # Form 3: jacobian(f1, f2, ...)
    funcs = [ast_to_sympy(a, ctx.assumptions, ctx.conventions) for a in node.args]
    if any(f is None for f in funcs):
        return None
    return (funcs, None)


class JacobianRule(BaseRule):
    """Build Jacobian matrix J and compute det(J) step by step for square transformations."""

    rule_id = "multivar.jacobian"
    domain = "multivar"
    rule_category = "multivar"
    phase = "evaluate"
    priority = 95
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return _unwrap_jacobian(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_jacobian(node, ctx)
        assert spec is not None
        raw_funcs, forced_vars = spec
        vars_seq = infer_canonical_vars(raw_funcs, min_dim=len(raw_funcs), force_vars=forced_vars)
        funcs = make_sym_map(raw_funcs, vars_seq)
        m, n = len(funcs), len(vars_seq)

        def_rows = [
            [f"\\frac{{\\partial f_{{{i + 1}}}}}{{\\partial {v.name}}}" for v in vars_seq]
            for i in range(m)
        ]
        def_mat_lx = (
            "\\begin{bmatrix} " + " \\\\ ".join(" & ".join(r) for r in def_rows) + " \\end{bmatrix}"
        )

        steps: list[SubstepDraft] = [
            make_mv_step(
                "multivar.jacobian.definition",
                "multivar",
                "rules.multivar.jacobian.definition",
                {"rows": m, "cols": n},
                "J",
                def_mat_lx,
                f"J = {def_mat_lx}",
            )
        ]

        entry_substeps: list[SubstepDraft] = []
        jac_rows: list[list[Any]] = []
        for i, f_i in enumerate(funcs):
            row: list[Any] = []
            for j, v_j in enumerate(vars_seq):
                d_ij = sp.simplify(sp.diff(f_i, v_j))
                row.append(d_ij)
                ver_ij = verify_partial_derivative(f_i, [v_j], d_ij, all_vars=vars_seq)
                entry_substeps.append(
                    make_mv_step(
                        "multivar.jacobian.entry",
                        "multivar",
                        "rules.multivar.jacobian.entry",
                        {"row": i + 1, "col": j + 1, "var": v_j.name},
                        f"\\frac{{\\partial f_{{{i + 1}}}}}{{\\partial {v_j.name}}}",
                        fmt_sp(d_ij),
                        (
                            f"J_{{{i + 1},{j + 1}}} = "
                            f"\\frac{{\\partial}}{{\\partial {v_j.name}}}"
                            f"\\left({fmt_sp(f_i)}\\right) = {fmt_sp(d_ij)}"
                        ),
                        granularity_min="detailed",
                        verification=ver_ij,
                    )
                )
            jac_rows.append(row)

        jac_mat = sp.Matrix(jac_rows)
        jac_lx = matrix_to_latex(jac_mat)
        ver_mat = verify_jacobian(funcs, vars_seq, jac_mat)
        steps.append(
            make_mv_step(
                "multivar.jacobian.matrix",
                "multivar",
                "rules.multivar.jacobian.matrix",
                {"rows": m, "cols": n},
                def_mat_lx,
                jac_lx,
                f"J = {jac_lx}",
                verification=ver_mat,
                substeps=tuple(entry_substeps),
            )
        )

        if m == n:
            if n == 1:
                det_raw = jac_mat[0, 0]
                det_steps: list[SubstepDraft] = []
            else:
                det_raw, det_steps = _laplace_eval(jac_mat)
            det_val = sp.trigsimp(sp.simplify(det_raw))
            det_ver = verify_jacobian(funcs, vars_seq, jac_mat, det_candidate=det_val)
            steps.append(
                make_mv_step(
                    "multivar.jacobian.determinant",
                    "multivar",
                    "rules.multivar.jacobian.determinant",
                    {"val": fmt_sp(det_val)},
                    f"\\det{jac_lx}",
                    fmt_sp(det_val),
                    f"\\det(J) = {fmt_sp(det_val)}",
                    verification=det_ver,
                    substeps=tuple(det_steps),
                )
            )
            res_ast = sympy_to_ast(det_val)
            assert res_ast is not None
            return RuleApplication(
                after=res_ast,
                explanation_key="rules.multivar.jacobian.determinant",
                explanation_params={"val": fmt_sp(det_val)},
                equation_line_latex=f"\\det(J) = {fmt_sp(det_val)}",
                steps_override=tuple(steps),
                is_terminal=True,
            )

        return RuleApplication(
            after=matrix_to_ast(jac_mat),
            explanation_key="rules.multivar.jacobian.matrix",
            explanation_params={"rows": m, "cols": n},
            equation_line_latex=f"J = {jac_lx}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _unwrap_jacobian(before, ctx)
        if spec is None:
            return passed_multivar()
        raw_funcs, forced_vars = spec
        vars_seq = infer_canonical_vars(raw_funcs, min_dim=len(raw_funcs), force_vars=forced_vars)
        funcs = make_sym_map(raw_funcs, vars_seq)
        jac_mat = sp.Matrix([[sp.simplify(sp.diff(f, v)) for v in vars_seq] for f in funcs])
        if isinstance(after, MatrixNode):
            return verify_jacobian(funcs, vars_seq, jac_mat)
        det_cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if det_cand is None:
            return VerificationResult(
                method="multivar_symbolic_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        [det_cand_mapped] = make_sym_map([det_cand], vars_seq)
        return verify_jacobian(funcs, vars_seq, jac_mat, det_candidate=det_cand_mapped)
