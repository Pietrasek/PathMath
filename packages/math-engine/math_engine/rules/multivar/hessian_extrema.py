"""Step-by-step Hessian matrix and multivariable extrema classification (Sylvester's criterion)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, SolutionSetNode, VectorTupleNode
from math_engine.rules.algebra.matrices._helpers import matrix_to_ast, matrix_to_latex
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.multivar._helpers import (
    extract_var_name,
    fmt_sp,
    infer_canonical_vars,
    make_mv_step,
    make_sym_map,
    passed_multivar,
)
from math_engine.verifier.multivar_verifier import (
    classify_sylvester,
    verify_hessian_extrema,
    verify_partial_derivative,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _unwrap_hessian_extrema(
    node: ExprNode,
) -> tuple[str, ExprNode, list[str] | None] | None:
    if isinstance(node, FuncCallNode) and node.name in ("hessian", "extrema"):
        if len(node.args) == 1:
            return (node.name, node.args[0], None)
        if len(node.args) == 2 and isinstance(node.args[1], VectorTupleNode):
            vnames = [extract_var_name(c) for c in node.args[1].components]
            if all(v is not None for v in vnames):
                return (node.name, node.args[0], [v for v in vnames if v is not None])
    return None


def _build_hessian_steps(
    expr_sp: Any,
    vars_seq: list[sp.Symbol],
) -> tuple[sp.Matrix, list[SubstepDraft]]:
    n = len(vars_seq)
    def_rows = [
        [
            f"\\frac{{\\partial^2 f}}{{\\partial {vars_seq[i].name}^2}}"
            if i == j
            else (
                f"\\frac{{\\partial^2 f}}"
                f"{{\\partial {vars_seq[i].name} \\partial {vars_seq[j].name}}}"
            )
            for j in range(n)
        ]
        for i in range(n)
    ]
    def_lx = (
        "\\begin{bmatrix} " + " \\\\ ".join(" & ".join(r) for r in def_rows) + " \\end{bmatrix}"
    )

    entry_substeps: list[SubstepDraft] = []
    h_rows: list[list[Any]] = []
    for i in range(n):
        row: list[Any] = []
        for j in range(n):
            h_ij = sp.simplify(sp.diff(expr_sp, vars_seq[i], vars_seq[j]))
            row.append(h_ij)
            ver_ij = verify_partial_derivative(
                expr_sp, [vars_seq[i], vars_seq[j]], h_ij, all_vars=vars_seq
            )
            entry_substeps.append(
                make_mv_step(
                    "multivar.hessian.entry",
                    "multivar",
                    "rules.multivar.hessian.entry",
                    {"row": i + 1, "col": j + 1, "v1": vars_seq[i].name, "v2": vars_seq[j].name},
                    f"H_{{{i + 1},{j + 1}}}",
                    fmt_sp(h_ij),
                    f"H_{{{i + 1},{j + 1}}} = {fmt_sp(h_ij)}",
                    granularity_min="detailed",
                    verification=ver_ij,
                )
            )
        h_rows.append(row)
    h_mat = sp.Matrix(h_rows)
    h_lx = matrix_to_latex(h_mat)
    ver_h = verify_hessian_extrema(expr_sp, vars_seq, h_mat)
    step = make_mv_step(
        "multivar.hessian.matrix",
        "multivar",
        "rules.multivar.hessian.matrix",
        {"dim": n},
        def_lx,
        h_lx,
        f"H = {h_lx}",
        verification=ver_h,
        substeps=tuple(entry_substeps),
    )
    return (h_mat, [step])


def _real_point_sort_key(pt: tuple[Any, ...]) -> tuple[float, ...]:
    keys: list[float] = []
    for c in pt:
        try:
            keys.append(float(c.evalf()))
        except Exception:
            keys.append(0.0)
    return tuple(keys)


def _solve_stationary_points(
    grad: list[Any], vars_seq: list[sp.Symbol]
) -> list[dict[sp.Symbol, Any]]:
    raw_sols = sp.solve([sp.Eq(g, 0) for g in grad], vars_seq, dict=True)
    real_pts: list[tuple[tuple[Any, ...], dict[sp.Symbol, Any]]] = []
    seen: set[str] = set()
    for sol in raw_sols:
        if any(v not in sol for v in vars_seq):
            continue
        vals = [sp.simplify(sol[v]) for v in vars_seq]
        if not all(v.is_real is True for v in vals):
            continue
        pt_dict = dict(zip(vars_seq, vals, strict=True))
        sig = tuple(fmt_sp(v) for v in vals)
        sig_key = ",".join(sig)
        if sig_key in seen:
            continue
        seen.add(sig_key)
        real_pts.append((tuple(vals), pt_dict))
    real_pts.sort(key=lambda item: _real_point_sort_key(item[0]))
    return [item[1] for item in real_pts]


class HessianExtremaRule(BaseRule):
    """Compute Hessian matrix or classify local extrema using Sylvester's criterion."""

    rule_id = "multivar.hessian_extrema"
    domain = "multivar"
    rule_category = "multivar"
    phase = "evaluate"
    priority = 95
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        spec = _unwrap_hessian_extrema(node)
        if spec is None:
            return False
        return ast_to_sympy(spec[1], ctx.assumptions, ctx.conventions) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_hessian_extrema(node)
        assert spec is not None
        op_name, expr_node, forced_vars = spec
        raw_expr = ast_to_sympy(expr_node, ctx.assumptions, ctx.conventions)
        assert raw_expr is not None

        vars_seq = infer_canonical_vars([raw_expr], min_dim=2, force_vars=forced_vars)
        [expr_sp] = make_sym_map([raw_expr], vars_seq)
        h_mat, h_steps = _build_hessian_steps(expr_sp, vars_seq)

        if op_name == "hessian":
            h_lx = matrix_to_latex(h_mat)
            return RuleApplication(
                after=matrix_to_ast(h_mat),
                explanation_key="rules.multivar.hessian.matrix",
                explanation_params={"dim": len(vars_seq)},
                equation_line_latex=f"H = {h_lx}",
                steps_override=tuple(h_steps),
                is_terminal=True,
            )

        # Extrema: (1) grad f = 0
        grad = [sp.simplify(sp.diff(expr_sp, v)) for v in vars_seq]
        grad_substeps = tuple(
            make_mv_step(
                "multivar.extrema.grad_eq",
                "multivar",
                "rules.multivar.extrema.grad_eq",
                {"var": v.name, "expr": fmt_sp(g_i)},
                f"\\frac{{\\partial f}}{{\\partial {v.name}}} = 0",
                f"{fmt_sp(g_i)} = 0",
                f"\\frac{{\\partial f}}{{\\partial {v.name}}} = {fmt_sp(g_i)} = 0",
                granularity_min="detailed",
            )
            for v, g_i in zip(vars_seq, grad, strict=True)
        )
        stat_pts = _solve_stationary_points(grad, vars_seq)
        sys_lx = (
            "\\begin{cases} " + " \\\\ ".join(f"{fmt_sp(g)} = 0" for g in grad) + " \\end{cases}"
        )

        if not stat_pts:
            steps = (
                make_mv_step(
                    "multivar.extrema.stationary_system",
                    "multivar",
                    "rules.multivar.extrema.no_stationary",
                    {},
                    sys_lx,
                    "\\emptyset",
                    f"{sys_lx} \\implies \\emptyset",
                    substeps=grad_substeps,
                ),
                *h_steps,
            )
            return RuleApplication(
                after=SolutionSetNode(
                    variable=",".join(v.name for v in vars_seq),
                    kind="empty",
                    latex_repr="\\emptyset",
                ),
                explanation_key="rules.multivar.extrema.no_stationary",
                explanation_params={},
                equation_line_latex="\\emptyset",
                steps_override=steps,
                is_terminal=True,
            )

        pts_lx = ", \\; ".join(
            f"\\left({', '.join(fmt_sp(pt[v]) for v in vars_seq)}\\right)" for pt in stat_pts
        )
        steps_list: list[SubstepDraft] = [
            make_mv_step(
                "multivar.extrema.stationary_system",
                "multivar",
                "rules.multivar.extrema.stationary_system",
                {"count": len(stat_pts), "points": pts_lx},
                sys_lx,
                pts_lx,
                f"{sys_lx} \\implies {pts_lx}",
                substeps=grad_substeps,
            ),
            *h_steps,
        ]

        summary_items: list[str] = []
        ver_records: list[tuple[dict[sp.Symbol, Any], list[Any], str]] = []
        for idx_pt, pt_map in enumerate(stat_pts, start=1):
            pt_coords = f"({', '.join(fmt_sp(pt_map[v]) for v in vars_seq)})"
            h_at = h_mat.subs(pt_map)
            h_at_lx = matrix_to_latex(h_at)
            minors, label = classify_sylvester(h_at)
            ver_records.append((pt_map, minors, label))

            minor_substeps: list[SubstepDraft] = []
            minor_eqs: list[str] = []
            for k, m_val in enumerate(minors, start=1):
                sub_mat = h_at[:k, :k]
                sub_lx = matrix_to_latex(sub_mat)
                minor_eqs.append(f"\\Delta_{{{k}}} = {fmt_sp(m_val)}")
                minor_substeps.append(
                    make_mv_step(
                        "multivar.extrema.sylvester_minor",
                        "multivar",
                        "rules.multivar.extrema.sylvester_minor",
                        {"k": k, "point": pt_coords, "val": fmt_sp(m_val)},
                        f"\\det{sub_lx}",
                        fmt_sp(m_val),
                        f"\\Delta_{{{k}}} = \\det{sub_lx} = {fmt_sp(m_val)}",
                        granularity_min="detailed",
                    )
                )

            f_val = sp.simplify(expr_sp.subs(pt_map))
            minors_str = ", \\; ".join(minor_eqs)
            pt_ver = verify_hessian_extrema(expr_sp, vars_seq, h_mat, [(pt_map, minors, label)])
            steps_list.append(
                make_mv_step(
                    "multivar.extrema.evaluate_hessian",
                    "multivar",
                    "rules.multivar.extrema.evaluate_hessian",
                    {"idx": idx_pt, "point": pt_coords},
                    matrix_to_latex(h_mat),
                    h_at_lx,
                    f"H{pt_coords} = {h_at_lx}",
                    verification=pt_ver,
                    substeps=tuple(minor_substeps),
                )
            )
            steps_list.append(
                make_mv_step(
                    f"multivar.extrema.classify_{label}",
                    "multivar",
                    f"rules.multivar.extrema.classify_{label}",
                    {
                        "point": pt_coords,
                        "minors": minors_str,
                        "f_val": fmt_sp(f_val),
                    },
                    minors_str,
                    f"{pt_coords}: \\text{{{label}}}",
                    f"P_{{{idx_pt}}}{pt_coords}: \\; {minors_str} \\implies \\text{{{label}}}",
                    verification=pt_ver,
                )
            )
            summary_items.append(f"{pt_coords}: \\text{{{label}}}")

        final_ver = verify_hessian_extrema(expr_sp, vars_seq, h_mat, ver_records)
        summary_lx = "; \\; ".join(summary_items)
        steps_list.append(
            make_mv_step(
                "multivar.extrema.summary",
                "multivar",
                "rules.multivar.extrema.summary",
                {"summary": summary_lx},
                pts_lx,
                summary_lx,
                summary_lx,
                verification=final_ver,
            )
        )

        return RuleApplication(
            after=SolutionSetNode(
                variable=",".join(v.name for v in vars_seq),
                kind="set",
                latex_repr=summary_lx,
            ),
            explanation_key="rules.multivar.extrema.summary",
            explanation_params={"summary": summary_lx},
            equation_line_latex=summary_lx,
            steps_override=tuple(steps_list),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _unwrap_hessian_extrema(before)
        if spec is None:
            return passed_multivar()
        raw_expr = ast_to_sympy(spec[1], ctx.assumptions, ctx.conventions)
        if raw_expr is None:
            return VerificationResult(
                method="multivar_symbolic_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        vars_seq = infer_canonical_vars([raw_expr], min_dim=2, force_vars=spec[2])
        [expr_sp] = make_sym_map([raw_expr], vars_seq)
        h_mat = sp.Matrix(
            [[sp.simplify(sp.diff(expr_sp, v1, v2)) for v2 in vars_seq] for v1 in vars_seq]
        )
        return verify_hessian_extrema(expr_sp, vars_seq, h_mat)
