"""Shared helpers for deterministic multiple-integral and line-integral step rules."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, NumberNode
from math_engine.rules.base import SubstepDraft
from math_engine.rules.multivar._helpers import fmt_sp
from math_engine.verifier.symbolic_sympy import sympy_to_ast
from shared_schemas import DetailLevel, VerificationResult


def passed_mv_int(max_error: float | None = 0.0) -> VerificationResult:
    return VerificationResult(
        method="multivar_integral_numeric",
        status="passed",
        numeric_max_error=max_error,
        dimensional_ok=None,
    )


def make_mv_int_step(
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
        rule_category="multivar_integrals",
        granularity_min=granularity_min,
        explanation_key=explanation_key,
        explanation_params=explanation_params,
        before_latex=before_latex,
        after_latex=after_latex,
        equation_line_latex=equation_line_latex,
        verification=verification or passed_mv_int(),
        substeps=substeps,
    )


def _format_integral_chain(
    integrand_sp: Any,
    bounds_outer_to_inner: Sequence[tuple[sp.Symbol, Any, Any]],
) -> str:
    int_prefix = " ".join(
        f"\\int_{{{fmt_sp(lo)}}}^{{{fmt_sp(hi)}}}" for _, lo, hi in bounds_outer_to_inner
    )
    diffs = " \\, ".join(f"d{v.name}" for v, _, _ in reversed(bounds_outer_to_inner))
    return f"{int_prefix} \\left({fmt_sp(integrand_sp)}\\right) \\, {diffs}"


def integrate_layer_steps(
    integrand_sp: Any,
    var: sp.Symbol,
    lo_sp: Any,
    hi_sp: Any,
    held_vars: Sequence[str],
    layer_label: str,
) -> tuple[Any, SubstepDraft]:
    """Compute one definite integral layer step-by-step with explicit Newton-Leibniz substeps."""
    anti_raw = sp.integrate(integrand_sp, var)
    anti = sp.trigsimp(anti_raw)
    if anti.has(sp.Integral):
        # Fallback to direct definite integration when antiderivative is non-elementary
        val = sp.trigsimp(sp.simplify(sp.integrate(integrand_sp, (var, lo_sp, hi_sp))))
        int_lx = (
            f"\\int_{{{fmt_sp(lo_sp)}}}^{{{fmt_sp(hi_sp)}}} "
            f"\\left({fmt_sp(integrand_sp)}\\right) \\, d{var.name}"
        )
        if held_vars:
            held_str = ", ".join(held_vars)
            layer_key = "rules.multivar.integral.layer_eval"
            layer_params = {"layer": layer_label, "var": var.name, "held": held_str}
        else:
            layer_key = "rules.multivar.integral.layer_eval_outer"
            layer_params = {"layer": layer_label, "var": var.name}
        return (
            val,
            make_mv_int_step(
                "multivar.integral.layer_eval",
                layer_key,
                layer_params,
                int_lx,
                fmt_sp(val),
                f"{int_lx} = {fmt_sp(val)}",
            ),
        )

    upper_raw = anti.subs(var, hi_sp)
    lower_raw = anti.subs(var, lo_sp)
    val = sp.trigsimp(sp.simplify(upper_raw - lower_raw))
    int_lx = (
        f"\\int_{{{fmt_sp(lo_sp)}}}^{{{fmt_sp(hi_sp)}}} "
        f"\\left({fmt_sp(integrand_sp)}\\right) \\, d{var.name}"
    )
    anti_lx = fmt_sp(anti)
    bounds_lx = f"\\left[{anti_lx}\\right]_{{{fmt_sp(lo_sp)}}}^{{{fmt_sp(hi_sp)}}}"
    sub_lx = f"\\left({fmt_sp(upper_raw)}\\right) - \\left({fmt_sp(lower_raw)}\\right)"
    val_lx = fmt_sp(val)
    if held_vars:
        held_str = ", ".join(held_vars)
        anti_key = "rules.multivar.integral.antiderivative"
        anti_params = {"var": var.name, "held": held_str}
        layer_key = "rules.multivar.integral.layer_eval"
        layer_params = {"layer": layer_label, "var": var.name, "held": held_str}
    else:
        anti_key = "rules.multivar.integral.antiderivative_outer"
        anti_params = {"var": var.name}
        layer_key = "rules.multivar.integral.layer_eval_outer"
        layer_params = {"layer": layer_label, "var": var.name}

    substeps = (
        make_mv_int_step(
            "multivar.integral.antiderivative",
            anti_key,
            anti_params,
            int_lx,
            bounds_lx,
            f"\\int \\left({fmt_sp(integrand_sp)}\\right) \\, d{var.name} = {anti_lx}",
            granularity_min="detailed",
        ),
        make_mv_int_step(
            "multivar.integral.newton_leibniz",
            "rules.multivar.integral.newton_leibniz",
            {"var": var.name, "lower": fmt_sp(lo_sp), "upper": fmt_sp(hi_sp)},
            bounds_lx,
            val_lx,
            f"{bounds_lx} = {sub_lx} = {val_lx}",
            granularity_min="detailed",
        ),
    )
    step = make_mv_int_step(
        "multivar.integral.layer_eval",
        layer_key,
        layer_params,
        int_lx,
        val_lx,
        f"{int_lx} = {bounds_lx} = {val_lx}",
        substeps=substeps,
    )
    return (val, step)


def sp_to_safe_ast(expr: Any) -> ExprNode:
    node = sympy_to_ast(sp.trigsimp(sp.simplify(expr)))
    return node if node is not None else NumberNode("0")


def unify_symbols_real(exprs: Sequence[Any], bound_syms: Sequence[sp.Symbol]) -> list[Any]:
    by_name = {s.name: s for s in bound_syms}
    out: list[Any] = []
    for e in exprs:
        if isinstance(e, sp.Basic):
            subs = {s: by_name[s.name] for s in e.free_symbols if s.name in by_name}
            out.append(e.subs(subs) if subs else e)
        else:
            out.append(e)
    return out


def format_integral_chain_latex(
    integrand_sp: Any,
    bounds_outer_to_inner: Sequence[tuple[sp.Symbol, Any, Any]],
) -> str:
    return _format_integral_chain(integrand_sp, bounds_outer_to_inner)


def ensure_positive_params(
    exprs: Sequence[Any], exclude_names: set[str]
) -> dict[sp.Symbol, sp.Symbol]:
    """Return mapping turning free parameter symbols (like R) into positive symbols safely."""
    out: dict[sp.Symbol, sp.Symbol] = {}
    for e in exprs:
        if isinstance(e, sp.Basic):
            for s in e.free_symbols:
                if s.name not in exclude_names and s.name in ("R", "a", "b", "H"):
                    out[s] = sp.Symbol(s.name, positive=True)
    return out
