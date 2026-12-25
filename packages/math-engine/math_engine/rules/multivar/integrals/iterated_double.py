"""Step-by-step iterated double integral rule (inner -> outer)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.nodes import ExprNode, IntegralNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.multivar._helpers import fmt_sp
from math_engine.rules.multivar.integrals._helpers import (
    format_integral_chain_latex,
    integrate_layer_steps,
    make_mv_int_step,
    passed_mv_int,
    sp_to_safe_ast,
    unify_symbols_real,
)
from math_engine.verifier.multivar_integral_verifier import verify_iterated_integral
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _unwrap_double(
    node: ExprNode,
) -> tuple[IntegralNode, IntegralNode] | None:
    if (
        isinstance(node, IntegralNode)
        and node.lower is not None
        and node.upper is not None
        and isinstance(node.integrand, IntegralNode)
        and node.integrand.lower is not None
        and node.integrand.upper is not None
        and not isinstance(node.integrand.integrand, IntegralNode)
    ):
        return (node, node.integrand)
    return None


class IteratedDoubleIntegralRule(BaseRule):
    """Evaluate definite double integrals from inner integral to outer integral."""

    rule_id = "multivar.integral.iterated_double"
    domain = "multivar"
    rule_category = "multivar_integrals"
    phase = "evaluate"
    priority = 97
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        pair = _unwrap_double(node)
        if pair is None:
            return False
        outer, inner = pair
        return all(
            ast_to_sympy(part, ctx.assumptions, ctx.conventions) is not None
            for part in (inner.integrand, inner.lower, inner.upper, outer.lower, outer.upper)
            if part is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        pair = _unwrap_double(node)
        assert pair is not None
        outer, inner = pair
        assert outer.lower is not None and outer.upper is not None
        assert inner.lower is not None and inner.upper is not None

        v_out = sp.Symbol(outer.variable, real=True)
        v_in = sp.Symbol(inner.variable, real=True)
        ig_raw = ast_to_sympy(inner.integrand, ctx.assumptions, ctx.conventions)
        in_lo_r = ast_to_sympy(inner.lower, ctx.assumptions, ctx.conventions)
        in_hi_r = ast_to_sympy(inner.upper, ctx.assumptions, ctx.conventions)
        out_lo_r = ast_to_sympy(outer.lower, ctx.assumptions, ctx.conventions)
        out_hi_r = ast_to_sympy(outer.upper, ctx.assumptions, ctx.conventions)
        ig, in_lo, in_hi, out_lo, out_hi = unify_symbols_real(
            [ig_raw, in_lo_r, in_hi_r, out_lo_r, out_hi_r], [v_out, v_in]
        )

        bounds = [(v_out, out_lo, out_hi), (v_in, in_lo, in_hi)]
        chain_lx = format_integral_chain_latex(ig, bounds)

        steps: list[SubstepDraft] = [
            make_mv_int_step(
                "multivar.integral.split_iterated",
                "rules.multivar.integral.split_iterated",
                {"order": 2, "inner_var": v_in.name, "outer_var": v_out.name},
                chain_lx,
                chain_lx,
                chain_lx,
            )
        ]

        inner_val, inner_step = integrate_layer_steps(
            ig, v_in, in_lo, in_hi, held_vars=[v_out.name], layer_label="inner"
        )
        steps.append(inner_step)

        outer_int_lx = (
            f"\\int_{{{fmt_sp(out_lo)}}}^{{{fmt_sp(out_hi)}}} "
            f"\\left({fmt_sp(inner_val)}\\right) \\, d{v_out.name}"
        )
        final_val, outer_step = integrate_layer_steps(
            inner_val, v_out, out_lo, out_hi, held_vars=[], layer_label="outer"
        )
        steps.append(outer_step)

        ver = verify_iterated_integral(ig, bounds, final_val)
        steps.append(
            make_mv_int_step(
                "multivar.integral.result",
                "rules.multivar.integral.result",
                {"val": fmt_sp(final_val)},
                outer_int_lx,
                fmt_sp(final_val),
                f"{chain_lx} = {fmt_sp(final_val)}",
                verification=ver,
            )
        )

        return RuleApplication(
            after=sp_to_safe_ast(final_val),
            explanation_key="rules.multivar.integral.result",
            explanation_params={"val": fmt_sp(final_val)},
            equation_line_latex=f"{chain_lx} = {fmt_sp(final_val)}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        pair = _unwrap_double(before)
        if pair is None:
            return passed_mv_int()
        outer, inner = pair
        assert outer.lower is not None and outer.upper is not None
        assert inner.lower is not None and inner.upper is not None
        v_out = sp.Symbol(outer.variable, real=True)
        v_in = sp.Symbol(inner.variable, real=True)
        ig_r = ast_to_sympy(inner.integrand, ctx.assumptions, ctx.conventions)
        in_lo_r = ast_to_sympy(inner.lower, ctx.assumptions, ctx.conventions)
        in_hi_r = ast_to_sympy(inner.upper, ctx.assumptions, ctx.conventions)
        out_lo_r = ast_to_sympy(outer.lower, ctx.assumptions, ctx.conventions)
        out_hi_r = ast_to_sympy(outer.upper, ctx.assumptions, ctx.conventions)
        cand_r = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if any(x is None for x in (ig_r, in_lo_r, in_hi_r, out_lo_r, out_hi_r, cand_r)):
            return VerificationResult(
                method="multivar_integral_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        ig, in_lo, in_hi, out_lo, out_hi, cand = unify_symbols_real(
            [ig_r, in_lo_r, in_hi_r, out_lo_r, out_hi_r, cand_r], [v_out, v_in]
        )
        return verify_iterated_integral(ig, [(v_out, out_lo, out_hi), (v_in, in_lo, in_hi)], cand)
