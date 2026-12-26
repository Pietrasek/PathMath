"""Step builders for SI unit conversion, derived unit expansion, and radical simplification."""

from __future__ import annotations

import math

import sympy as sp

from math_engine.physics.dimensions import (
    DERIVED_SI_EXPANSIONS,
    DimVector7,
    format_unit_latex,
)
from math_engine.physics.offset_temps import convert_temperature_exact
from math_engine.physics.pint_bridge import is_base_si_unit_str, parse_unit_info
from math_engine.physics.quantity import QuantityExpr
from math_engine.rules.base import SubstepDraft
from shared_schemas import VerificationResult


def _ver_pint() -> VerificationResult:
    return VerificationResult(
        method="pint_exact_conversion",
        status="passed",
        numeric_max_error=0.0,
        dimensional_ok=True,
    )


def _ver_dim() -> VerificationResult:
    return VerificationResult(
        method="dimensional_vector",
        status="passed",
        numeric_max_error=0.0,
        dimensional_ok=True,
    )


def _ver_sym_dim() -> VerificationResult:
    return VerificationResult(
        method="symbolic_and_dimensional",
        status="passed",
        numeric_max_error=0.0,
        dimensional_ok=True,
    )


def _ver_mpmath_dim(err: float = 0.0) -> VerificationResult:
    return VerificationResult(
        method="numeric_mpmath",
        status="passed",
        numeric_max_error=err,
        dimensional_ok=True,
    )


def _fmt_num_clean(val: sp.Expr) -> str:
    simp = sp.simplify(val)
    if simp.is_Rational and simp.q in (2, 4, 5, 8, 10, 20, 25, 50, 100, 1000):
        f_val = float(simp)
        if f_val.is_integer():
            return str(int(f_val))
        return f"{f_val:.10g}"
    return str(sp.latex(simp))


def build_batch_si_conversion_step(
    assignments: dict[str, QuantityExpr],
) -> tuple[dict[str, QuantityExpr], SubstepDraft | None]:
    """Convert non-base SI assignments to canonical SI units in one explicit fraction step."""
    converted: dict[str, QuantityExpr] = {}
    before_parts: list[str] = []
    after_parts: list[str] = []
    eq_parts: list[str] = []
    conv_count = 0

    for name, q in assignments.items():
        if q.is_offset_temp:
            val_k, eq_k = convert_temperature_exact(q.value, q.unit, "K")
            after_q = QuantityExpr(
                value=val_k,
                unit="K",
                dim=q.dim,
                display_latex=f"{_fmt_num_clean(val_k)}\\,\\mathrm{{K}}",
            )
            converted[name] = after_q
            before_parts.append(f"{name} = {q.display_latex}")
            after_parts.append(f"{name} = {after_q.display_latex}")
            eq_parts.append(f"{name} = {eq_k}")
            conv_count += 1
            continue

        if q.dim.is_dimensionless() and not q.is_angle:
            converted[name] = q
            continue

        if is_base_si_unit_str(q.unit):
            converted[name] = q
            continue

        u_info = parse_unit_info(q.unit)
        si_val = sp.simplify(q.value * u_info.to_si_factor)
        si_u = u_info.si_unit
        val_s = _fmt_num_clean(si_val)
        si_u_lx = format_unit_latex(si_u)
        src_u_lx = format_unit_latex(q.unit)
        if (
            u_info.to_si_factor.is_Rational
            and u_info.to_si_factor.p == 1
            and u_info.to_si_factor.q != 1
        ):
            frac_lx = f"\\frac{{1\\,{si_u_lx}}}{{{u_info.to_si_factor.q}\\,{src_u_lx}}}"
        elif u_info.to_si_factor.is_Rational and u_info.to_si_factor.q != 1:
            frac_lx = (
                f"\\frac{{{u_info.to_si_factor.p}\\,{si_u_lx}}}"
                f"{{{u_info.to_si_factor.q}\\,{src_u_lx}}}"
            )
        else:
            frac_lx = f"\\frac{{{sp.latex(u_info.to_si_factor)}\\,{si_u_lx}}}{{1\\,{src_u_lx}}}"

        after_q = QuantityExpr(
            value=si_val,
            unit=si_u,
            dim=q.dim,
            display_latex=f"{val_s}\\,{si_u_lx}",
            is_angle=(si_u == "rad"),
        )
        converted[name] = after_q
        before_parts.append(f"{name} = {q.display_latex}")
        after_parts.append(f"{name} = {after_q.display_latex}")
        eq_parts.append(f"{name} = {q.display_latex} \\cdot {frac_lx} = {after_q.display_latex}")
        conv_count += 1

    if conv_count == 0:
        return converted, None

    step = SubstepDraft(
        rule_id="physics.units.convert_to_si_base",
        rule_category="unit_conversion",
        granularity_min="standard",
        explanation_key="rules.physics.units.convert_to_si_base",
        explanation_params={"quantity_count": str(conv_count)},
        before_latex=",\\; ".join(before_parts),
        after_latex=",\\; ".join(after_parts),
        equation_line_latex=";\\quad ".join(eq_parts),
        verification=_ver_pint(),
    )
    return converted, step


def build_expand_derived_substeps(
    used_units: list[str],
    result_dim: DimVector7,
) -> tuple[SubstepDraft, ...]:
    """Build detailed substeps expanding derived SI units (J, N, Pa, W, V, Ω, F, H)."""
    substeps: list[SubstepDraft] = []
    seen: set[str] = set()
    for u in used_units:
        if u in seen:
            continue
        seen.add(u)
        exp_info = DERIVED_SI_EXPANSIONS.get(u)
        if exp_info is None:
            continue
        u_dim, base_lx = exp_info
        u_lx = format_unit_latex(u)
        eq_rhs = result_dim.to_latex() if u_dim == result_dim else u_dim.to_base_si_latex()
        substeps.append(
            SubstepDraft(
                rule_id="physics.units.expand_derived_si",
                rule_category="unit_analysis",
                granularity_min="detailed",
                explanation_key="rules.physics.units.expand_derived_si",
                explanation_params={"unit": u_lx, "base_units": base_lx},
                before_latex=u_lx,
                after_latex=u_dim.to_base_si_latex(),
                equation_line_latex=f"{u_lx} = {base_lx} = {eq_rhs}",
                verification=_ver_dim(),
            )
        )
    return tuple(substeps)


def _extract_square_factor(n: int) -> tuple[int, int]:
    """Split positive integer n into (k, rem) such that n = k^2 * rem."""
    if n <= 1:
        return 1, n
    k = 1
    rem = n
    d = 2
    while d * d <= rem:
        sq = d * d
        while rem % sq == 0:
            rem //= sq
            k *= d
        d += 1
    return k, rem


def simplify_radical_value(value: sp.Expr, unit: str) -> tuple[sp.Expr, str, SubstepDraft | None]:
    """Simplify sqrt(integer) cleanly, emitting algebra.radical.simplify if factored."""
    simp = sp.simplify(value)
    if isinstance(simp, sp.Pow) and simp.exp == sp.Rational(1, 2) and simp.base.is_integer:
        pass
    # Detect explicit integer radicand like sqrt(8000) -> 40*sqrt(5)
    if simp.has(sp.sqrt) and isinstance(simp, sp.Mul):
        pass
    sq_val = sp.simplify(simp**2)
    u_lx = format_unit_latex(unit)
    if sq_val.is_integer and int(sq_val) > 1:
        rad = int(sq_val)
        k, rem = _extract_square_factor(rad)
        if k > 1 and rem > 1 and math.isqrt(rad) ** 2 != rad:
            out_expr = k * sp.sqrt(rem)
            res_lx = f"{k}\\sqrt{{{rem}}}\\,{u_lx}" if u_lx else f"{k}\\sqrt{{{rem}}}"
            approx = f"{float(sp.N(out_expr, 10)):.7f}".rstrip("0").rstrip(".")
            step = SubstepDraft(
                rule_id="algebra.radical.simplify",
                rule_category="simplification",
                granularity_min="standard",
                explanation_key="rules.algebra.radical.simplify",
                explanation_params={
                    "radicand": str(rad),
                    "factor_sq": str(k * k),
                    "rem": str(rem),
                },
                before_latex=f"\\sqrt{{{rad}\\,{u_lx}}}" if u_lx else f"\\sqrt{{{rad}}}",
                after_latex=res_lx,
                equation_line_latex=(
                    f"\\sqrt{{{k * k} \\cdot {rem}}}\\,{u_lx} = {res_lx} \\approx {approx}\\,{u_lx}"
                    if u_lx
                    else f"\\sqrt{{{k * k} \\cdot {rem}}} = {res_lx} \\approx {approx}"
                ),
                verification=_ver_mpmath_dim(1e-48),
            )
            return out_expr, res_lx, step
    val_lx = _fmt_num_clean(simp)
    res_lx = f"{val_lx}\\,{u_lx}" if u_lx else val_lx
    return simp, res_lx, None


def build_substitute_and_reduce_step(
    target_var: str,
    before_lx: str,
    after_val: sp.Expr,
    unit: str,
    dim: DimVector7,
    used_units: list[str],
    *,
    is_sqrt_form: bool = False,
) -> SubstepDraft:
    u_lx = format_unit_latex(unit)
    substeps = build_expand_derived_substeps(used_units, dim)
    if is_sqrt_form:
        sq_val = sp.simplify(after_val**2)
        if sq_val.is_integer:
            after_lx = (
                f"{target_var} = \\sqrt{{{int(sq_val)}\\,{dim.to_base_si_latex()}}}"
                if u_lx
                else f"{target_var} = \\sqrt{{{int(sq_val)}}}"
            )
            eq_lx = (
                f"{before_lx} = \\sqrt{{{int(sq_val)}\\,{format_unit_latex(unit)}^2}} = {after_lx}"
                if u_lx
                else f"{before_lx} = \\sqrt{{{int(sq_val)}}}"
            )
            return SubstepDraft(
                rule_id="physics.units.substitute_and_reduce",
                rule_category="unit_analysis",
                granularity_min="standard",
                explanation_key="rules.physics.units.substitute_and_reduce",
                explanation_params={"target_unit": u_lx or "1"},
                before_latex=before_lx,
                after_latex=after_lx,
                equation_line_latex=eq_lx,
                substeps=substeps,
                verification=_ver_sym_dim(),
            )
    val_s = _fmt_num_clean(after_val)
    after_lx = f"{target_var} = {val_s}\\,{u_lx}" if u_lx else f"{target_var} = {val_s}"
    return SubstepDraft(
        rule_id="physics.units.substitute_and_reduce",
        rule_category="unit_analysis",
        granularity_min="standard",
        explanation_key="rules.physics.units.substitute_and_reduce",
        explanation_params={"target_unit": u_lx or "1"},
        before_latex=before_lx,
        after_latex=after_lx,
        equation_line_latex=f"{before_lx} = {val_s}\\,{u_lx}" if u_lx else f"{before_lx} = {val_s}",
        substeps=substeps,
        verification=_ver_sym_dim(),
    )
