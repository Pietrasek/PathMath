"""Step-by-step iterated triple integral rule (inner -> middle -> outer)."""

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


def _unwrap_triple(
    node: ExprNode,
) -> tuple[IntegralNode, IntegralNode, IntegralNode] | None:
    if (
        isinstance(node, IntegralNode)
        and node.lower is not None
        and node.upper is not None
        and isinstance(node.integrand, IntegralNode)
        and node.integrand.lower is not None
        and node.integrand.upper is not None
        and isinstance(node.integrand.integrand, IntegralNode)
        and node.integrand.integrand.lower is not None
        and node.integrand.integrand.upper is not None
    ):
        return (node, node.integrand, node.integrand.integrand)
    return None


class IteratedTripleIntegralRule(BaseRule):
    """Evaluate definite triple integrals layer by layer (innermost -> middle -> outer)."""

    rule_id = "multivar.integral.iterated_triple"
    domain = "multivar"
    rule_category = "multivar_integrals"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        triple = _unwrap_triple(node)
        if triple is None:
            return False
        outer, mid, inner = triple
        parts = (
            inner.integrand,
            inner.lower,
            inner.upper,
            mid.lower,
            mid.upper,
            outer.lower,
            outer.upper,
        )
        return all(
            ast_to_sympy(p, ctx.assumptions, ctx.conventions) is not None
            for p in parts
            if p is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        triple = _unwrap_triple(node)
        assert triple is not None
        outer, mid, inner = triple
        assert outer.lower is not None and outer.upper is not None
        assert mid.lower is not None and mid.upper is not None
        assert inner.lower is not None and inner.upper is not None

        v_out = sp.Symbol(outer.variable, real=True)
        v_mid = sp.Symbol(mid.variable, real=True)
        v_in = sp.Symbol(inner.variable, real=True)
        vals = unify_symbols_real(
            [
                ast_to_sympy(inner.integrand, ctx.assumptions, ctx.conventions),
                ast_to_sympy(inner.lower, ctx.assumptions, ctx.conventions),
                ast_to_sympy(inner.upper, ctx.assumptions, ctx.conventions),
                ast_to_sympy(mid.lower, ctx.assumptions, ctx.conventions),
                ast_to_sympy(mid.upper, ctx.assumptions, ctx.conventions),
                ast_to_sympy(outer.lower, ctx.assumptions, ctx.conventions),
                ast_to_sympy(outer.upper, ctx.assumptions, ctx.conventions),
            ],
            [v_out, v_mid, v_in],
        )
        ig, in_lo, in_hi, mid_lo, mid_hi, out_lo, out_hi = vals
        bounds = [(v_out, out_lo, out_hi), (v_mid, mid_lo, mid_hi), (v_in, in_lo, in_hi)]
        chain_lx = format_integral_chain_latex(ig, bounds)

        steps: list[SubstepDraft] = [
            make_mv_int_step(
                "multivar.integral.split_iterated",
                "rules.multivar.integral.split_iterated",
                {"order": 3, "inner_var": v_in.name, "outer_var": v_out.name},
                chain_lx,
                chain_lx,
                chain_lx,
            )
        ]

        v1, s1 = integrate_layer_steps(
            ig, v_in, in_lo, in_hi, held_vars=[v_mid.name, v_out.name], layer_label="inner"
        )
        steps.append(s1)
        v2, s2 = integrate_layer_steps(
            v1, v_mid, mid_lo, mid_hi, held_vars=[v_out.name], layer_label="middle"
        )
        steps.append(s2)
        final_val, s3 = integrate_layer_steps(
            v2, v_out, out_lo, out_hi, held_vars=[], layer_label="outer"
        )
        steps.append(s3)

        ver = verify_iterated_integral(ig, bounds, final_val)
        steps.append(
            make_mv_int_step(
                "multivar.integral.result",
                "rules.multivar.integral.result",
                {"val": fmt_sp(final_val)},
                chain_lx,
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
        triple = _unwrap_triple(before)
        if triple is None:
            return passed_mv_int()
        outer, mid, inner = triple
        assert outer.lower is not None and outer.upper is not None
        assert mid.lower is not None and mid.upper is not None
        assert inner.lower is not None and inner.upper is not None
        v_out = sp.Symbol(outer.variable, real=True)
        v_mid = sp.Symbol(mid.variable, real=True)
        v_in = sp.Symbol(inner.variable, real=True)
        raw = [
            ast_to_sympy(inner.integrand, ctx.assumptions, ctx.conventions),
            ast_to_sympy(inner.lower, ctx.assumptions, ctx.conventions),
            ast_to_sympy(inner.upper, ctx.assumptions, ctx.conventions),
            ast_to_sympy(mid.lower, ctx.assumptions, ctx.conventions),
            ast_to_sympy(mid.upper, ctx.assumptions, ctx.conventions),
            ast_to_sympy(outer.lower, ctx.assumptions, ctx.conventions),
            ast_to_sympy(outer.upper, ctx.assumptions, ctx.conventions),
            ast_to_sympy(after, ctx.assumptions, ctx.conventions),
        ]
        if any(x is None for x in raw):
            return VerificationResult(
                method="multivar_integral_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        ig, in_lo, in_hi, mid_lo, mid_hi, out_lo, out_hi, cand = unify_symbols_real(
            raw, [v_out, v_mid, v_in]
        )
        bounds = [(v_out, out_lo, out_hi), (v_mid, mid_lo, mid_hi), (v_in, in_lo, in_hi)]
        return verify_iterated_integral(ig, bounds, cand)
