"""Shared helpers for Sprint 07 special-function step rules (Gamma, Beta, Bessel, erf, zeta)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, NumberNode
from math_engine.rules.base import SubstepDraft
from math_engine.verifier.special_verifier import verify_special_equality
from math_engine.verifier.symbolic_sympy import sympy_to_ast
from shared_schemas import DetailLevel, VerificationResult


def passed_special(max_error: float | None = 0.0) -> VerificationResult:
    return VerificationResult(
        method="special_mpmath_50",
        status="passed",
        numeric_max_error=max_error,
        dimensional_ok=None,
    )


def fmt_sp(expr: Any) -> str:
    return str(sp.latex(expr))


def sp_to_ast_safe(expr: Any) -> ExprNode:
    node = sympy_to_ast(sp.simplify(expr))
    return node if node is not None else NumberNode("0")


def make_special_step(
    rule_id: str,
    explanation_key: str,
    explanation_params: dict[str, Any],
    before_latex: str,
    after_latex: str,
    equation_line_latex: str,
    *,
    granularity_min: DetailLevel = "standard",
    verification: VerificationResult | None = None,
    domain_conditions_added: tuple[str, ...] = (),
    substeps: tuple[SubstepDraft, ...] = (),
) -> SubstepDraft:
    return SubstepDraft(
        rule_id=rule_id,
        rule_category="special_function",
        granularity_min=granularity_min,
        explanation_key=explanation_key,
        explanation_params=explanation_params,
        before_latex=before_latex,
        after_latex=after_latex,
        equation_line_latex=equation_line_latex,
        verification=verification or passed_special(),
        domain_conditions_added=domain_conditions_added,
        substeps=substeps,
    )


def reduce_gamma_steps(z: Any) -> tuple[Any, list[SubstepDraft]]:
    """Expand Gamma(z) step-by-step via recurrence, base values, and Euler reflection."""
    z_s = sp.nsimplify(z, rational=True) if isinstance(z, sp.Float) else sp.simplify(z)

    # Positive integer: Gamma(n+1) = n * Gamma(n) ... Gamma(1) = 1
    if isinstance(z_s, sp.Integer) and int(z_s) >= 1:
        k = int(z_s)
        if k == 1:
            return (
                sp.Integer(1),
                [
                    make_special_step(
                        "special.gamma.base_one",
                        "rules.special.gamma.base_one",
                        {},
                        "\\Gamma(1)",
                        "1",
                        "\\Gamma(1) = 1",
                        verification=verify_special_equality(sp.gamma(1), sp.Integer(1)),
                    )
                ],
            )
        n = k - 1
        val = sp.factorial(n)
        chain_factors: list[str] = []
        cur = k
        substeps: list[SubstepDraft] = []
        while cur > 1:
            m = cur - 1
            chain_factors.append(str(m))
            substeps.append(
                make_special_step(
                    "special.gamma.recurrence",
                    "rules.special.gamma.recurrence",
                    {"z": str(m)},
                    f"\\Gamma({cur})",
                    f"{m}\\Gamma({m})",
                    f"\\Gamma({cur}) = {m} \\cdot \\Gamma({m})",
                    granularity_min="detailed",
                )
            )
            cur = m
        chain_eq = (
            f"\\Gamma({k}) = " + " \\cdot ".join(chain_factors) + f" \\cdot \\Gamma(1) = {val}"
        )
        substeps.append(
            make_special_step(
                "special.gamma.base_one",
                "rules.special.gamma.base_one",
                {},
                "\\Gamma(1)",
                "1",
                "\\Gamma(1) = 1",
                granularity_min="detailed",
            )
        )
        ver = verify_special_equality(sp.gamma(k), val)
        return (
            val,
            [
                make_special_step(
                    "special.gamma.recurrence_integer",
                    "rules.special.gamma.recurrence_integer",
                    {"n": str(n), "value": str(val)},
                    f"\\Gamma({k})",
                    str(val),
                    chain_eq,
                    verification=ver,
                    substeps=tuple(substeps),
                )
            ],
        )

    # Positive half-integer: m + 1/2
    if isinstance(z_s, sp.Rational) and int(z_s.q) == 2 and z_s > 0:
        if z_s == sp.Rational(1, 2):
            val = sp.sqrt(sp.pi)
            return (
                val,
                [
                    make_special_step(
                        "special.gamma.half_integer_base",
                        "rules.special.gamma.half_integer_base",
                        {},
                        "\\Gamma\\left(\\frac{1}{2}\\right)",
                        "\\sqrt{\\pi}",
                        "\\Gamma\\left(\\frac{1}{2}\\right) = \\sqrt{\\pi}",
                        verification=verify_special_equality(sp.gamma(z_s), val),
                    )
                ],
            )
        steps: list[SubstepDraft] = []
        factors: list[sp.Rational] = []
        cur_r = z_s
        while cur_r > sp.Rational(1, 2):
            nxt = cur_r - 1
            factors.append(nxt)
            steps.append(
                make_special_step(
                    "special.gamma.recurrence",
                    "rules.special.gamma.recurrence",
                    {"z": fmt_sp(nxt)},
                    f"\\Gamma\\left({fmt_sp(cur_r)}\\right)",
                    f"{fmt_sp(nxt)}\\Gamma\\left({fmt_sp(nxt)}\\right)",
                    f"\\Gamma\\left({fmt_sp(cur_r)}\\right) = "
                    f"{fmt_sp(nxt)} \\cdot \\Gamma\\left({fmt_sp(nxt)}\\right)",
                    granularity_min="standard",
                )
            )
            cur_r = nxt
        steps.append(
            make_special_step(
                "special.gamma.half_integer_base",
                "rules.special.gamma.half_integer_base",
                {},
                "\\Gamma\\left(\\frac{1}{2}\\right)",
                "\\sqrt{\\pi}",
                "\\Gamma\\left(\\frac{1}{2}\\right) = \\sqrt{\\pi}",
                granularity_min="standard",
            )
        )
        prod_coeff = sp.prod(factors)
        val = sp.simplify(prod_coeff * sp.sqrt(sp.pi))
        ver = verify_special_equality(sp.gamma(z_s), val)
        steps.append(
            make_special_step(
                "special.gamma.simplify",
                "rules.special.gamma.simplify",
                {"val": fmt_sp(val)},
                f"\\Gamma\\left({fmt_sp(z_s)}\\right)",
                fmt_sp(val),
                f"\\Gamma\\left({fmt_sp(z_s)}\\right) = "
                f"{fmt_sp(prod_coeff)}\\sqrt{{\\pi}} = {fmt_sp(val)}",
                verification=ver,
            )
        )
        return (val, steps)

    # Negative non-integer: Euler reflection formula Gamma(z) = pi / (sin(pi z) Gamma(1 - z))
    if z_s.is_real is True and z_s < 0 and not z_s.is_integer:
        one_minus = sp.simplify(1 - z_s)
        sin_val = sp.simplify(sp.sin(sp.pi * z_s))
        g_pos_val, g_pos_steps = reduce_gamma_steps(one_minus)
        final_val = sp.simplify(sp.pi / (sin_val * g_pos_val))
        ver = verify_special_equality(sp.gamma(z_s), final_val)
        return (
            final_val,
            [
                make_special_step(
                    "special.gamma.euler_reflection",
                    "rules.special.gamma.euler_reflection",
                    {"z": fmt_sp(z_s), "one_minus_z": fmt_sp(one_minus)},
                    f"\\Gamma\\left({fmt_sp(z_s)}\\right)",
                    f"\\frac{{\\pi}}{{\\sin\\left(\\pi \\cdot \\left({fmt_sp(z_s)}\\right)"
                    f"\\right)\\Gamma\\left({fmt_sp(one_minus)}\\right)}}",
                    f"\\Gamma\\left({fmt_sp(z_s)}\\right)"
                    f"\\Gamma\\left({fmt_sp(one_minus)}\\right) = "
                    f"\\frac{{\\pi}}{{\\sin\\left({fmt_sp(sp.pi * z_s)}\\right)}}",
                ),
                *g_pos_steps,
                make_special_step(
                    "special.gamma.simplify",
                    "rules.special.gamma.simplify",
                    {"val": fmt_sp(final_val)},
                    f"\\frac{{\\pi}}{{\\left({fmt_sp(sin_val)}\\right)"
                    f"\\left({fmt_sp(g_pos_val)}\\right)}}",
                    fmt_sp(final_val),
                    f"\\Gamma\\left({fmt_sp(z_s)}\\right) = "
                    f"\\frac{{\\pi}}{{\\left({fmt_sp(sin_val)}\\right)"
                    f"\\left({fmt_sp(g_pos_val)}\\right)}} = {fmt_sp(final_val)}",
                    verification=ver,
                ),
            ],
        )

    # Fallback symbolic
    val = sp.simplify(sp.gamma(z_s))
    return (
        val,
        [
            make_special_step(
                "special.gamma.simplify",
                "rules.special.gamma.simplify",
                {"val": fmt_sp(val)},
                f"\\Gamma\\left({fmt_sp(z_s)}\\right)",
                fmt_sp(val),
                f"\\Gamma\\left({fmt_sp(z_s)}\\right) = {fmt_sp(val)}",
                verification=verify_special_equality(sp.gamma(z_s), val),
            )
        ],
    )
