"""Step-by-step partial derivative rule (single, higher-order, mixed, Schwarz check)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import DerivativeNode, ExprNode, PartialDerivNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.multivar._helpers import (
    build_partial_term_substeps,
    fmt_sp,
    infer_canonical_vars,
    make_mv_step,
    make_sym_map,
    passed_multivar,
)
from math_engine.verifier.multivar_verifier import verify_partial_derivative
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _extract_partial_spec(node: ExprNode) -> tuple[ExprNode, tuple[str, ...]] | None:
    if isinstance(node, PartialDerivNode):
        return (node.expr, node.variables)
    if isinstance(node, DerivativeNode) and node.partial:
        return (node.expr, (node.variable,) * node.order)
    return None


def _partial_op_latex(vars_seq: Sequence_vars) -> str:
    if len(vars_seq) == 1:
        return f"\\frac{{\\partial}}{{\\partial {vars_seq[0]}}}"
    denom = " ".join(f"\\partial {v}" for v in vars_seq)
    return f"\\frac{{\\partial^{{{len(vars_seq)}}}}}{{{denom}}}"


Sequence_vars = tuple[str, ...]


class PartialDerivativeRule(BaseRule):
    """Evaluate single, higher-order, and mixed partial derivatives step by step."""

    rule_id = "multivar.partial_derivative"
    domain = "multivar"
    rule_category = "multivar"
    phase = "evaluate"
    priority = 96
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        spec = _extract_partial_spec(node)
        if spec is None:
            return False
        expr_node, _vars = spec
        return ast_to_sympy(expr_node, ctx.assumptions, ctx.conventions) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _extract_partial_spec(node)
        assert spec is not None
        expr_node, var_names = spec
        raw_expr = ast_to_sympy(expr_node, ctx.assumptions, ctx.conventions)
        assert raw_expr is not None

        all_vars = infer_canonical_vars([raw_expr], force_vars=None)
        existing_names = {s.name for s in all_vars}
        for vn in var_names:
            if vn not in existing_names:
                all_vars.append(sp.Symbol(vn, real=True))
                existing_names.add(vn)
        by_name = {s.name: s for s in all_vars}
        [expr_sp] = make_sym_map([raw_expr], all_vars)

        # Right-to-left Leibniz order: d^2 f / (dx dy) = d/dx (df/dy)
        diff_syms_rtl = [by_name[vn] for vn in reversed(var_names)]
        steps: list[SubstepDraft] = []
        current: Any = expr_sp
        total_k = len(diff_syms_rtl)
        for i, sym in enumerate(diff_syms_rtl):
            remaining_vars = var_names[: total_k - 1 - i]
            held = [v.name for v in all_vars if v.name != sym.name]
            held_str = ", ".join(held) if held else "\\emptyset"
            nxt = sp.simplify(sp.diff(current, sym))
            cur_lx = fmt_sp(current)
            nxt_lx = fmt_sp(nxt)
            substeps = build_partial_term_substeps(current, sym, all_vars)
            ver = verify_partial_derivative(current, [sym], nxt, all_vars=all_vars)
            if remaining_vars:
                prefix = _partial_op_latex(remaining_vars)
                eq_line = (
                    f"{prefix}\\left(\\frac{{\\partial}}{{\\partial {sym.name}}}"
                    f"\\left({cur_lx}\\right)\\right) = {prefix}\\left({nxt_lx}\\right)"
                )
            else:
                eq_line = (
                    f"\\frac{{\\partial}}{{\\partial {sym.name}}}\\left({cur_lx}\\right) = {nxt_lx}"
                )
            steps.append(
                make_mv_step(
                    "multivar.partial.differentiate",
                    "multivar",
                    "rules.multivar.partial.differentiate",
                    {"var": sym.name, "held": held_str},
                    f"\\frac{{\\partial}}{{\\partial {sym.name}}}\\left({cur_lx}\\right)",
                    nxt_lx,
                    eq_line,
                    verification=ver,
                    substeps=substeps,
                )
            )
            current = nxt

        # Schwarz / Clairaut symmetry check for mixed partials of order >= 2
        if len(set(var_names)) >= 2:
            rev_syms = list(reversed(diff_syms_rtl))
            rev_res = sp.simplify(sp.diff(expr_sp, *rev_syms))
            is_equal = sp.simplify(current - rev_res) == 0
            if is_equal:
                orig_op = _partial_op_latex(var_names)
                swapped_op = _partial_op_latex(tuple(reversed(var_names)))
                steps.append(
                    make_mv_step(
                        "multivar.partial.schwarz_check",
                        "multivar",
                        "rules.multivar.partial.schwarz_check",
                        {"expr": fmt_sp(expr_sp)},
                        f"{swapped_op}\\left({fmt_sp(expr_sp)}\\right)",
                        fmt_sp(rev_res),
                        (f"{orig_op} f = {swapped_op} f = {fmt_sp(current)}"),
                        granularity_min="detailed",
                        verification=passed_multivar(0.0),
                    )
                )

        res_ast = sympy_to_ast(current)
        assert res_ast is not None
        final_ver = verify_partial_derivative(expr_sp, diff_syms_rtl, current, all_vars=all_vars)
        # Attach final multi-var verification to last primary step if single step
        if steps:
            last = steps[-1]
            steps[-1] = make_mv_step(
                last.rule_id,
                last.rule_category,
                last.explanation_key,
                last.explanation_params,
                last.before_latex,
                last.after_latex,
                last.equation_line_latex,
                granularity_min=last.granularity_min,
                verification=final_ver,
                substeps=last.substeps,
            )

        return RuleApplication(
            after=res_ast,
            explanation_key="rules.multivar.partial.differentiate",
            explanation_params={"var": var_names[0], "held": ""},
            equation_line_latex=f"{to_latex(node)} = {fmt_sp(current)}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _extract_partial_spec(before)
        if spec is None:
            return passed_multivar()
        expr_node, var_names = spec
        raw_expr = ast_to_sympy(expr_node, ctx.assumptions, ctx.conventions)
        cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if raw_expr is None or cand is None:
            return VerificationResult(
                method="multivar_symbolic_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        all_vars = infer_canonical_vars([raw_expr])
        existing = {s.name for s in all_vars}
        for vn in var_names:
            if vn not in existing:
                all_vars.append(sp.Symbol(vn, real=True))
                existing.add(vn)
        by_name = {s.name: s for s in all_vars}
        [expr_sp, cand_sp] = make_sym_map([raw_expr, cand], all_vars)
        diff_syms_rtl = [by_name[vn] for vn in reversed(var_names)]
        return verify_partial_derivative(expr_sp, diff_syms_rtl, cand_sp, all_vars=all_vars)
