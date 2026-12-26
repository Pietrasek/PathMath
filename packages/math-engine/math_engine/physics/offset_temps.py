"""Offset temperature detection, exact rational conversions, and safety guards."""

from __future__ import annotations

import sympy as sp

from math_engine.physics.dimensions import DIM_TEMP
from math_engine.rules.base import DimensionalRuleError
from shared_schemas import DimensionalOperand

_OFFSET_ALIASES: dict[str, str] = {
    "°C": "degC",
    "degC": "degC",
    "celsius": "degC",
    "C_deg": "degC",
    "°F": "degF",
    "degF": "degF",
    "fahrenheit": "degF",
}

_DELTA_ALIASES: dict[str, str] = {
    "ΔK": "delta_K",
    "delta_K": "delta_K",
    "Δ°C": "delta_degC",
    "delta_degC": "delta_degC",
    "Δ°F": "delta_degF",
    "delta_degF": "delta_degF",
}

_ABSOLUTE_TEMP: frozenset[str] = frozenset({"K", "kelvin"})

_KELVIN_OFFSET = sp.Rational(5463, 20)  # 273.15 exact


def canonical_offset_temp_unit(raw: str) -> str | None:
    return _OFFSET_ALIASES.get(raw.strip())


def canonical_delta_temp_unit(raw: str) -> str | None:
    return _DELTA_ALIASES.get(raw.strip())


def is_offset_temp_unit(raw: str) -> bool:
    return canonical_offset_temp_unit(raw) is not None


def is_delta_temp_unit(raw: str) -> bool:
    return canonical_delta_temp_unit(raw) is not None


def is_temperature_unit(raw: str) -> bool:
    s = raw.strip()
    return s in _ABSOLUTE_TEMP or is_offset_temp_unit(s) or is_delta_temp_unit(s)


def display_temp_unit(canonical: str) -> str:
    return {
        "degC": "°C",
        "degF": "°F",
        "K": "K",
        "delta_K": "ΔK",
        "delta_degC": "Δ°C",
        "delta_degF": "Δ°F",
    }.get(canonical, canonical)


def _fmt_temp_expr(val: sp.Expr) -> str:
    """Format terminating decimal rationals cleanly (e.g. 6003/20 -> 300.15)."""
    simp = sp.simplify(val)
    if simp.is_Integer:
        return str(int(simp))
    if isinstance(simp, sp.Rational):
        den = int(simp.q)
        while den % 2 == 0:
            den //= 2
        while den % 5 == 0:
            den //= 5
        if den == 1:
            return f"{float(simp):.10g}"
    return str(sp.latex(simp))


def convert_temperature_exact(value: sp.Expr, src_raw: str, dst_raw: str) -> tuple[sp.Expr, str]:
    """Convert offset/delta/absolute temperature using exact SymPy rationals.

    Returns (converted_value, formula_latex).
    """
    src = (
        canonical_offset_temp_unit(src_raw) or canonical_delta_temp_unit(src_raw) or src_raw.strip()
    )
    dst = (
        canonical_offset_temp_unit(dst_raw) or canonical_delta_temp_unit(dst_raw) or dst_raw.strip()
    )
    if src in _ABSOLUTE_TEMP:
        src = "K"
    if dst in _ABSOLUTE_TEMP:
        dst = "K"

    if src == dst:
        return sp.simplify(value), _fmt_temp_expr(value)

    # Delta conversions
    if src in ("delta_K", "delta_degC") and dst in ("delta_K", "delta_degC"):
        return sp.simplify(value), _fmt_temp_expr(value)
    if src in ("delta_K", "delta_degC") and dst == "delta_degF":
        out = sp.simplify(value * sp.Rational(9, 5))
        return out, f"{_fmt_temp_expr(value)} \\cdot \\frac{{9}}{{5}} = {_fmt_temp_expr(out)}"
    if src == "delta_degF" and dst in ("delta_K", "delta_degC"):
        out = sp.simplify(value * sp.Rational(5, 9))
        return out, f"{_fmt_temp_expr(value)} \\cdot \\frac{{5}}{{9}} = {_fmt_temp_expr(out)}"

    # Convert src -> K first
    if src == "degC":
        val_k = sp.simplify(value + _KELVIN_OFFSET)
        step_to_k = f"{_fmt_temp_expr(value)} + 273.15 = {_fmt_temp_expr(val_k)}\\,\\mathrm{{K}}"
    elif src == "degF":
        val_k = sp.simplify((value - 32) * sp.Rational(5, 9) + _KELVIN_OFFSET)
        step_to_k = (
            f"\\left({_fmt_temp_expr(value)} - 32\\right) \\cdot \\frac{{5}}{{9}} + 273.15 = "
            f"{_fmt_temp_expr(val_k)}\\,\\mathrm{{K}}"
        )
    elif src == "K":
        val_k = sp.simplify(value)
        step_to_k = f"{_fmt_temp_expr(val_k)}\\,\\mathrm{{K}}"
    else:
        raise DimensionalRuleError(
            code="OFFSET_TEMP_INVALID_OP",
            message_key="errors.dimensional.offset_temp_invalid_op",
            message_params={"operation": f"{src_raw} -> {dst_raw}", "reason": "incompatible_temp"},
            detail=f"Cannot convert temperature from {src_raw} to {dst_raw}.",
        )

    if dst == "K":
        return val_k, step_to_k
    if dst == "degC":
        out = sp.simplify(val_k - _KELVIN_OFFSET)
        if src == "degF":
            out_f = sp.simplify((value - 32) * sp.Rational(5, 9))
            return out_f, (
                f"\\left({_fmt_temp_expr(value)} - 32\\right) \\cdot \\frac{{5}}{{9}} = "
                f"{_fmt_temp_expr(out_f)}\\,\\mathrm{{°C}}"
            )
        return out, f"{_fmt_temp_expr(val_k)} - 273.15 = {_fmt_temp_expr(out)}\\,\\mathrm{{°C}}"
    if dst == "degF":
        if src == "degC":
            out_c = sp.simplify(value * sp.Rational(9, 5) + 32)
            return out_c, (
                f"{_fmt_temp_expr(value)} \\cdot \\frac{{9}}{{5}} + 32 = "
                f"{_fmt_temp_expr(out_c)}\\,\\mathrm{{°F}}"
            )
        out = sp.simplify((val_k - _KELVIN_OFFSET) * sp.Rational(9, 5) + 32)
        return out, (
            f"\\left({_fmt_temp_expr(val_k)} - 273.15\\right) \\cdot \\frac{{9}}{{5}} + 32 = "
            f"{_fmt_temp_expr(out)}\\,\\mathrm{{°F}}"
        )

    raise DimensionalRuleError(
        code="OFFSET_TEMP_INVALID_OP",
        message_key="errors.dimensional.offset_temp_invalid_op",
        message_params={"operation": f"{src_raw} -> {dst_raw}", "reason": "incompatible_temp"},
        detail=f"Cannot convert temperature from {src_raw} to {dst_raw}.",
    )


def validate_offset_temp_op(
    op: str,
    lhs_latex: str,
    lhs_unit: str,
    lhs_is_offset: bool,
    rhs_latex: str,
    rhs_unit: str,
    rhs_is_offset: bool,
    rhs_exponent: sp.Expr | None = None,
) -> None:
    """Reject physically invalid operations on offset temperatures (°C, °F)."""
    if not lhs_is_offset and not rhs_is_offset:
        return

    invalid = False
    reason = ""
    if op in ("*", "/"):
        invalid = True
        reason = "mul_div_offset"
    elif op == "^":
        if lhs_is_offset and rhs_exponent is not None and rhs_exponent != 1:
            invalid = True
            reason = "pow_offset"
    elif op == "+" and lhs_is_offset and rhs_is_offset:
        invalid = True
        reason = "add_two_offsets"

    if invalid:
        operands = [
            DimensionalOperand(
                latex=lhs_latex,
                unit=lhs_unit,
                dimension_vector=DIM_TEMP.to_schema(),
            ),
            DimensionalOperand(
                latex=rhs_latex,
                unit=rhs_unit,
                dimension_vector=DIM_TEMP.to_schema(),
            ),
        ]
        raise DimensionalRuleError(
            code="OFFSET_TEMP_INVALID_OP",
            message_key="errors.dimensional.offset_temp_invalid_op",
            message_params={
                "operation": f"{lhs_latex} {op} {rhs_latex}",
                "reason": reason,
            },
            detail=f"Invalid operation '{op}' on offset temperature ({reason}).",
            operands=operands,
        )
