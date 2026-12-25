"""Step-by-step multivariable Taylor expansion rule (default order 2, capped at 4)."""

from __future__ import annotations

import math
from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, VectorTupleNode
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.multivar._helpers import (
    extract_var_name,
    fmt_sp,
    make_mv_step,
    make_sym_map,
    passed_multivar,
)
from math_engine.verifier.multivar_verifier import verify_multivar_taylor
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _unwrap_taylor_mv(
    node: ExprNode, ctx: RuleContext
) -> tuple[Any, list[str], list[Any], int] | None:
    if not isinstance(node, FuncCallNode):
        return None
    # Form 1: \operatorname{taylor}(f, (x, y), (x0, y0), N)
    if (
        node.name == "taylor"
        and len(node.args) == 4
        and isinstance(node.args[1], VectorTupleNode)
        and isinstance(node.args[2], VectorTupleNode)
    ):
        expr = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        vnames = [extract_var_name(v) for v in node.args[1].components]
        center = [
            ast_to_sympy(c, ctx.assumptions, ctx.conventions) for c in node.args[2].components
        ]
        order_sp = ast_to_sympy(node.args[3], ctx.assumptions, ctx.conventions)
        if (
            expr is None
            or any(v is None for v in vnames)
            or any(c is None for c in center)
            or not isinstance(order_sp, sp.Integer)
            or len(vnames) != len(center)
        ):
            return None
        return (expr, [v for v in vnames if v is not None], center, int(order_sp))
    # Form 2: \operatorname{taylormv}(f, x, y, x0, y0, N)
    if node.name == "taylormv" and len(node.args) == 6:
        expr = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        v1 = extract_var_name(node.args[1])
        v2 = extract_var_name(node.args[2])
        c1 = ast_to_sympy(node.args[3], ctx.assumptions, ctx.conventions)
        c2 = ast_to_sympy(node.args[4], ctx.assumptions, ctx.conventions)
        order_sp = ast_to_sympy(node.args[5], ctx.assumptions, ctx.conventions)
        if (
            expr is None
            or v1 is None
            or v2 is None
            or c1 is None
            or c2 is None
            or not isinstance(order_sp, sp.Integer)
        ):
            return None
        return (expr, [v1, v2], [c1, c2], int(order_sp))
    # Form 3: \operatorname{taylormv}(f, (x, y), (x0, y0)) -> default order 2
    if (
        node.name == "taylormv"
        and len(node.args) == 3
        and isinstance(node.args[1], VectorTupleNode)
        and isinstance(node.args[2], VectorTupleNode)
    ):
        expr = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        vnames = [extract_var_name(v) for v in node.args[1].components]
        center = [
            ast_to_sympy(c, ctx.assumptions, ctx.conventions) for c in node.args[2].components
        ]
        if (
            expr is None
            or any(v is None for v in vnames)
            or any(c is None for c in center)
            or len(vnames) != len(center)
        ):
            return None
        return (expr, [v for v in vnames if v is not None], center, 2)
    return None


def _multi_indices(dim: int, total: int) -> list[tuple[int, ...]]:
    if dim == 1:
        return [(total,)]
    out: list[tuple[int, ...]] = []
    for first in range(total, -1, -1):
        for rest in _multi_indices(dim - 1, total - first):
            out.append((first, *rest))
    return out


class TaylorMultivarRule(BaseRule):
    """Expand a multivariable function in Taylor series up to order N (<= 4) around P_0."""

    rule_id = "multivar.taylor_multivar"
    domain = "multivar"
    rule_category = "multivar"
    phase = "evaluate"
    priority = 95
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return _unwrap_taylor_mv(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_taylor_mv(node, ctx)
        assert spec is not None
        raw_expr, var_names, center_vals, order = spec
        if order < 0 or order > 4:
            raise DomainRuleError(
                code="TAYLOR_ORDER_OUT_OF_RANGE",
                message_key="errors.multivar.invalid_vector_dim",
                message_params={"dim": order},
                detail=f"Multivariable Taylor order must be between 0 and 4, got {order}.",
            )

        vars_seq = [sp.Symbol(v, real=True) for v in var_names]
        [expr_sp] = make_sym_map([raw_expr], vars_seq)
        center_map = dict(zip(vars_seq, center_vals, strict=True))
        pt_lx = f"({', '.join(fmt_sp(c) for c in center_vals)})"

        formula_lx = (
            f"T_{{{order}}} = \\sum_{{|\\alpha| \\le {order}}} "
            "\\frac{1}{\\alpha!}\\, D^{\\alpha}f(P_0)\\, (\\mathbf{x} - P_0)^{\\alpha}"
        )
        steps: list[SubstepDraft] = [
            make_mv_step(
                "multivar.taylor.formula",
                "multivar",
                "rules.multivar.taylor.formula",
                {"order": order, "point": pt_lx},
                f"f\\left({', '.join(v.name for v in vars_seq)}\\right)",
                formula_lx,
                formula_lx,
            )
        ]

        f0 = sp.simplify(expr_sp.subs(center_map))
        steps.append(
            make_mv_step(
                "multivar.taylor.value_at_center",
                "multivar",
                "rules.multivar.taylor.value_at_center",
                {"point": pt_lx, "val": fmt_sp(f0)},
                f"f{pt_lx}",
                fmt_sp(f0),
                f"f{pt_lx} = {fmt_sp(f0)}",
            )
        )

        poly = f0
        for total_k in range(1, order + 1):
            order_terms: list[Any] = []
            substeps: list[SubstepDraft] = []
            for alpha in _multi_indices(len(vars_seq), total_k):
                diff_args: list[sp.Symbol] = []
                denom = 1
                dx_factors: list[Any] = []
                d_label_parts: list[str] = []
                for sym, c0, power in zip(vars_seq, center_vals, alpha, strict=True):
                    if power > 0:
                        diff_args.extend([sym] * power)
                        denom *= math.factorial(power)
                        dx_factors.append((sym - c0) ** power)
                        d_label_parts.append(
                            f"\\partial {sym.name}^{{{power}}}"
                            if power > 1
                            else f"\\partial {sym.name}"
                        )
                deriv_expr = sp.diff(expr_sp, *diff_args)
                deriv_at = sp.simplify(deriv_expr.subs(center_map))
                coeff = sp.Rational(1, denom) * deriv_at
                monom = sp.prod(dx_factors)
                term_k = sp.simplify(coeff * monom)
                order_terms.append(term_k)
                op_lbl = f"\\frac{{\\partial^{{{total_k}}} f}}{{{' '.join(d_label_parts)}}}"
                substeps.append(
                    make_mv_step(
                        "multivar.taylor.partial_eval",
                        "multivar",
                        "rules.multivar.taylor.partial_eval",
                        {"order": total_k, "point": pt_lx, "val": fmt_sp(deriv_at)},
                        f"{op_lbl}{pt_lx}",
                        fmt_sp(deriv_at),
                        f"{op_lbl}{pt_lx} = {fmt_sp(deriv_at)}",
                        granularity_min="detailed",
                    )
                )
            layer_sum = sp.simplify(sum(order_terms))
            poly = sp.simplify(poly + layer_sum)
            steps.append(
                make_mv_step(
                    "multivar.taylor.order_term",
                    "multivar",
                    "rules.multivar.taylor.order_term",
                    {"order": total_k, "val": fmt_sp(layer_sum)},
                    f"T_{{{total_k}}}",
                    fmt_sp(layer_sum),
                    f"T^{{({total_k})}} = {fmt_sp(layer_sum)}",
                    substeps=tuple(substeps),
                )
            )

        poly_final = sp.expand(poly)
        ver = verify_multivar_taylor(expr_sp, vars_seq, center_vals, order, poly_final)
        steps.append(
            make_mv_step(
                "multivar.taylor.assemble",
                "multivar",
                "rules.multivar.taylor.assemble",
                {"order": order, "result": fmt_sp(poly_final)},
                formula_lx,
                fmt_sp(poly_final),
                f"T_{{{order}}} = {fmt_sp(poly_final)}",
                verification=ver,
            )
        )

        res_ast = sympy_to_ast(poly_final)
        assert res_ast is not None
        return RuleApplication(
            after=res_ast,
            explanation_key="rules.multivar.taylor.assemble",
            explanation_params={"order": order, "result": fmt_sp(poly_final)},
            equation_line_latex=f"T_{{{order}}} = {fmt_sp(poly_final)}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _unwrap_taylor_mv(before, ctx)
        if spec is None:
            return passed_multivar()
        raw_expr, var_names, center_vals, order = spec
        cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if cand is None:
            return VerificationResult(
                method="multivar_symbolic_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        vars_seq = [sp.Symbol(v, real=True) for v in var_names]
        [expr_sp, cand_sp] = make_sym_map([raw_expr, cand], vars_seq)
        return verify_multivar_taylor(expr_sp, vars_seq, center_vals, order, cand_sp)
