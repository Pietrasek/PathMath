"""Isolated Pint unit registry bridge providing exact symbolic conversion factors.

Pint objects are strictly quarantined inside this module and MUST NEVER enter
SymPy calculus functions (sympy.diff / sympy.integrate).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from typing import Any

import pint
import sympy as sp

from math_engine.physics.dimensions import (
    DIM_ONE,
    DIM_TEMP,
    DimVector7,
    format_si_unit_from_dim,
    preferred_si_unit,
)
from math_engine.physics.offset_temps import (
    canonical_delta_temp_unit,
    canonical_offset_temp_unit,
    display_temp_unit,
)
from math_engine.rules.base import DimensionalRuleError
from shared_schemas import DimensionalOperand

_UREG: pint.UnitRegistry[Any] = pint.UnitRegistry(autoconvert_offset_to_baseunit=False)

_UNIT_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("Ω", "ohm"),
    ("μ", "u"),
    ("µ", "u"),
    ("·", "*"),
    ("×", "*"),
    ("−", "-"),
)

_EXACT_SI_FACTORS: dict[str, tuple[sp.Expr, str, DimVector7]] = {
    "deg": (sp.pi / 180, "rad", DIM_ONE),
    "degree": (sp.pi / 180, "rad", DIM_ONE),
    "rad": (sp.Integer(1), "rad", DIM_ONE),
    "rad/s": (sp.Integer(1), "rad/s", DimVector7.from_mapping(T=-1)),
    "Hz": (sp.Integer(1), "Hz", DimVector7.from_mapping(T=-1)),
    "kHz": (sp.Integer(1000), "Hz", DimVector7.from_mapping(T=-1)),
    "MHz": (sp.Integer(10**6), "Hz", DimVector7.from_mapping(T=-1)),
    "rpm": (sp.pi / 30, "rad/s", DimVector7.from_mapping(T=-1)),
    "km/h": (sp.Rational(5, 18), "m/s", DimVector7.from_mapping(L=1, T=-1)),
    "m/s": (sp.Integer(1), "m/s", DimVector7.from_mapping(L=1, T=-1)),
    "cm/s": (sp.Rational(1, 100), "m/s", DimVector7.from_mapping(L=1, T=-1)),
    "km": (sp.Integer(1000), "m", DimVector7.from_mapping(L=1)),
    "cm": (sp.Rational(1, 100), "m", DimVector7.from_mapping(L=1)),
    "mm": (sp.Rational(1, 1000), "m", DimVector7.from_mapping(L=1)),
    "um": (sp.Rational(1, 10**6), "m", DimVector7.from_mapping(L=1)),
    "nm": (sp.Rational(1, 10**9), "m", DimVector7.from_mapping(L=1)),
    "g": (sp.Rational(1, 1000), "kg", DimVector7.from_mapping(M=1)),
    "mg": (sp.Rational(1, 10**6), "kg", DimVector7.from_mapping(M=1)),
    "t": (sp.Integer(1000), "kg", DimVector7.from_mapping(M=1)),
    "kJ": (sp.Integer(1000), "J", DimVector7.from_mapping(M=1, L=2, T=-2)),
    "MJ": (sp.Integer(10**6), "J", DimVector7.from_mapping(M=1, L=2, T=-2)),
    "mJ": (sp.Rational(1, 1000), "J", DimVector7.from_mapping(M=1, L=2, T=-2)),
    "kN": (sp.Integer(1000), "N", DimVector7.from_mapping(M=1, L=1, T=-2)),
    "kW": (sp.Integer(1000), "W", DimVector7.from_mapping(M=1, L=2, T=-3)),
    "MW": (sp.Integer(10**6), "W", DimVector7.from_mapping(M=1, L=2, T=-3)),
    "kPa": (sp.Integer(1000), "Pa", DimVector7.from_mapping(M=1, L=-1, T=-2)),
    "MPa": (sp.Integer(10**6), "Pa", DimVector7.from_mapping(M=1, L=-1, T=-2)),
    "mA": (sp.Rational(1, 1000), "A", DimVector7.from_mapping(I=1)),
    "kV": (sp.Integer(1000), "V", DimVector7.from_mapping(M=1, L=2, T=-3, I=-1)),
    "mV": (sp.Rational(1, 1000), "V", DimVector7.from_mapping(M=1, L=2, T=-3, I=-1)),
    "uF": (sp.Rational(1, 10**6), "F", DimVector7.from_mapping(M=-1, L=-2, T=4, I=2)),
    "nF": (sp.Rational(1, 10**9), "F", DimVector7.from_mapping(M=-1, L=-2, T=4, I=2)),
    "pF": (sp.Rational(1, 10**12), "F", DimVector7.from_mapping(M=-1, L=-2, T=4, I=2)),
    "mH": (sp.Rational(1, 1000), "H", DimVector7.from_mapping(M=1, L=2, T=-2, I=-2)),
    "kohm": (sp.Integer(1000), "Ω", DimVector7.from_mapping(M=1, L=2, T=-3, I=-2)),
    "Mohm": (sp.Integer(10**6), "Ω", DimVector7.from_mapping(M=1, L=2, T=-3, I=-2)),
    "min": (sp.Integer(60), "s", DimVector7.from_mapping(T=1)),
    "h": (sp.Integer(3600), "s", DimVector7.from_mapping(T=1)),
    "ms": (sp.Rational(1, 1000), "s", DimVector7.from_mapping(T=1)),
    "L": (sp.Rational(1, 1000), "m^3", DimVector7.from_mapping(L=3)),
    "mL": (sp.Rational(1, 10**6), "m^3", DimVector7.from_mapping(L=3)),
    "eV": (sp.Rational(1602176634, 10**28), "J", DimVector7.from_mapping(M=1, L=2, T=-2)),
    "keV": (sp.Rational(1602176634, 10**25), "J", DimVector7.from_mapping(M=1, L=2, T=-2)),
    "MeV": (sp.Rational(1602176634, 10**22), "J", DimVector7.from_mapping(M=1, L=2, T=-2)),
    "pm": (sp.Rational(1, 10**12), "m", DimVector7.from_mapping(L=1)),
    "uH": (sp.Rational(1, 10**6), "H", DimVector7.from_mapping(M=1, L=2, T=-2, I=-2)),
    "mF": (sp.Rational(1, 1000), "F", DimVector7.from_mapping(M=-1, L=-2, T=4, I=2)),
    "dm**3": (sp.Rational(1, 1000), "m^3", DimVector7.from_mapping(L=3)),
    "cm**3": (sp.Rational(1, 10**6), "m^3", DimVector7.from_mapping(L=3)),
    "cal": (sp.Rational(4184, 1000), "J", DimVector7.from_mapping(M=1, L=2, T=-2)),
    "kcal": (sp.Integer(4184), "J", DimVector7.from_mapping(M=1, L=2, T=-2)),
    "kmol": (sp.Integer(1000), "mol", DimVector7.from_mapping(N=1)),
    "bar": (sp.Integer(10**5), "Pa", DimVector7.from_mapping(M=1, L=-1, T=-2)),
    "atm": (sp.Integer(101325), "Pa", DimVector7.from_mapping(M=1, L=-1, T=-2)),
    "J/K": (sp.Integer(1), "J/K", DimVector7.from_mapping(M=1, L=2, T=-2, Theta=-1)),
    "J/(mol*K)": (
        sp.Integer(1),
        "J/(mol·K)",
        DimVector7.from_mapping(M=1, L=2, T=-2, N=-1, Theta=-1),
    ),
    "N/m": (sp.Integer(1), "N/m", DimVector7.from_mapping(M=1, T=-2)),
    "kg*m/s": (sp.Integer(1), "kg·m/s", DimVector7.from_mapping(M=1, L=1, T=-1)),
    "J*s": (sp.Integer(1), "J·s", DimVector7.from_mapping(M=1, L=2, T=-1)),
    "l": (sp.Rational(1, 1000), "m^3", DimVector7.from_mapping(L=3)),
    "kOhm": (sp.Integer(1000), "Ω", DimVector7.from_mapping(M=1, L=2, T=-3, I=-2)),
    "MOhm": (sp.Integer(10**6), "Ω", DimVector7.from_mapping(M=1, L=2, T=-3, I=-2)),
}


@dataclass(frozen=True, slots=True)
class UnitInfo:
    raw: str
    display_unit: str
    pint_str: str
    dim: DimVector7
    to_si_factor: sp.Expr
    si_unit: str
    is_offset_temp: bool = False
    is_delta_temp: bool = False
    is_angle: bool = False


def normalize_unit_text(raw: str) -> str:
    """Normalize LaTeX/Unicode unit syntax into a Pint-parseable unit expression."""
    text = raw.strip()
    text = text.replace(r"\Omega", "ohm").replace(r"\mu", "u").replace(r"\Delta", "delta_")
    text = text.replace(r"\cdot", "*").replace(r"\times", "*")
    text = re.sub(r"\^\{\s*\\circ\s*\}|\^\\circ", "°", text)
    text = text.replace("{", "").replace("}", "")
    for src, dst in _UNIT_REPLACEMENTS:
        text = text.replace(src, dst)
    # Remove spaces after SI prefixes like "u F" -> "uF", "k ohm" -> "kohm"
    text = re.sub(r"\b([kMGTmµunp])\s+(ohm|F|H|V|A|W|J|N|Pa|Hz|m|g|s|L)\b", r"\1\2", text)
    text = text.replace("^", "**")
    text = re.sub(r"\s+", " ", text).strip()
    if text in ("°C", "degC", "celsius"):
        return "degC"
    if text in ("°F", "degF", "fahrenheit"):
        return "degF"
    if text in ("ΔK", "delta_K", "delta_degC", "Δ°C"):
        return "delta_degC"
    if text in ("delta_degF", "Δ°F"):
        return "delta_degF"
    return text


def _display_unit_text(raw: str, pint_str: str) -> str:
    s = raw.strip()
    s = s.replace(r"\Omega", "Ω").replace(r"\mu", "μ").replace(r"\Delta", "Δ")
    s = re.sub(r"\s+", "", s)
    if s in ("degC", "°C", "celsius"):
        return "°C"
    if s in ("degF", "°F", "fahrenheit"):
        return "°F"
    if s in ("ohm", "Ω"):
        return "Ω"
    if s in ("uF", "μF"):
        return "μF"
    if s in ("kohm", "kΩ"):
        return "kΩ"
    if s in ("Mohm", "MΩ"):
        return "MΩ"
    if s in ("delta_K", "ΔK"):
        return "ΔK"
    if s in ("delta_degC", "Δ°C"):
        return "Δ°C"
    if s in ("delta_degF", "Δ°F"):
        return "Δ°F"
    return s or pint_str


def _float_to_exact_sympy(val: float) -> sp.Expr:
    if not math.isfinite(val):
        return sp.Float(val)
    if abs(val - round(val)) < 1e-12:
        return sp.Integer(int(round(val)))
    frac = Fraction(val).limit_denominator(10**9)
    if abs(float(frac) - val) <= max(1e-12, 1e-10 * abs(val)):
        return sp.Rational(frac.numerator, frac.denominator)
    # Check common multiples of pi (e.g. deg->rad, rpm->rad/s)
    ratio_pi = val / math.pi
    frac_pi = Fraction(ratio_pi).limit_denominator(10**6)
    if abs(float(frac_pi) * math.pi - val) <= max(1e-12, 1e-10 * abs(val)):
        return sp.Rational(frac_pi.numerator, frac_pi.denominator) * sp.pi
    return sp.Rational(str(val))


@lru_cache(maxsize=256)
def parse_unit_info(raw: str) -> UnitInfo:
    """Parse a unit string into isolated UnitInfo with exact SI conversion factor."""
    norm = normalize_unit_text(raw)
    display = _display_unit_text(raw, norm)

    off = canonical_offset_temp_unit(raw) or canonical_offset_temp_unit(norm)
    if off is not None:
        return UnitInfo(
            raw=raw,
            display_unit=display_temp_unit(off),
            pint_str=off,
            dim=DIM_TEMP,
            to_si_factor=sp.Integer(1),
            si_unit="K",
            is_offset_temp=True,
        )

    delt = canonical_delta_temp_unit(raw) or canonical_delta_temp_unit(norm)
    if delt is not None:
        fac = sp.Rational(5, 9) if delt == "delta_degF" else sp.Integer(1)
        return UnitInfo(
            raw=raw,
            display_unit=display_temp_unit(delt),
            pint_str="delta_degF" if delt == "delta_degF" else "delta_degC",
            dim=DIM_TEMP,
            to_si_factor=fac,
            si_unit="ΔK",
            is_delta_temp=True,
        )

    if norm in ("1", "dimensionless", ""):
        return UnitInfo(
            raw=raw,
            display_unit="1",
            pint_str="dimensionless",
            dim=DIM_ONE,
            to_si_factor=sp.Integer(1),
            si_unit="1",
        )

    # Check exact fast-path table
    exact = _EXACT_SI_FACTORS.get(norm)
    if exact is not None:
        fac, si_u, dim = exact
        is_ang = norm in ("deg", "degree", "rad")
        return UnitInfo(
            raw=raw,
            display_unit=display,
            pint_str=norm,
            dim=dim,
            to_si_factor=fac,
            si_unit=si_u,
            is_angle=is_ang,
        )

    try:
        pu = _UREG.parse_units(norm)
    except Exception as exc:
        raise DimensionalRuleError(
            code="UNKNOWN_UNIT",
            message_key="errors.dimensional.unknown_unit",
            message_params={"unit": raw},
            detail=f"Unknown or unsupported unit: {raw}",
        ) from exc

    dim = DimVector7.from_pint_dimensionality(pu.dimensionality)
    is_angle = str(pu) in ("radian", "degree", "arcminute", "arcsecond", "gradian", "turn")
    if is_angle:
        q_rad = (1 * pu).to("radian")
        fac = _float_to_exact_sympy(float(q_rad.magnitude))
        return UnitInfo(
            raw=raw,
            display_unit=display,
            pint_str=norm,
            dim=DIM_ONE,
            to_si_factor=fac,
            si_unit="rad",
            is_angle=True,
        )

    base_q = (1 * pu).to_base_units()
    factor_exact = _float_to_exact_sympy(float(base_q.magnitude))
    si_unit = preferred_si_unit(dim)
    if si_unit == "1/s" and ("Hz" in norm or "hz" in norm):
        si_unit = "Hz"
    elif si_unit == "1/s" and "rad" in norm:
        si_unit = "rad/s"
    return UnitInfo(
        raw=raw,
        display_unit=display,
        pint_str=norm,
        dim=dim,
        to_si_factor=factor_exact,
        si_unit=si_unit if si_unit != "1" else format_si_unit_from_dim(dim),
        is_angle=False,
    )


def conversion_factor_exact(src_unit: str, dst_unit: str) -> tuple[sp.Expr, UnitInfo, UnitInfo]:
    """Compute exact multiplicative factor src -> dst for non-offset units."""
    src_info = parse_unit_info(src_unit)
    dst_info = parse_unit_info(dst_unit)

    if src_info.dim != dst_info.dim:
        raise DimensionalRuleError(
            code="DIMENSIONAL_MISMATCH_CONVERT",
            message_key="errors.dimensional.mismatch_convert",
            message_params={
                "src_unit": src_info.display_unit,
                "src_dim": src_info.dim.to_latex(),
                "dst_unit": dst_info.display_unit,
                "dst_dim": dst_info.dim.to_latex(),
            },
            detail=(
                f"Cannot convert {src_info.display_unit} {src_info.dim.to_latex()} "
                f"to {dst_info.display_unit} {dst_info.dim.to_latex()}."
            ),
            operands=[
                DimensionalOperand(
                    latex=f"\\mathrm{{{src_info.display_unit}}}",
                    unit=src_info.display_unit,
                    dimension_vector=src_info.dim.to_schema(),
                ),
                DimensionalOperand(
                    latex=f"\\mathrm{{{dst_info.display_unit}}}",
                    unit=dst_info.display_unit,
                    dimension_vector=dst_info.dim.to_schema(),
                ),
            ],
        )

    factor = sp.simplify(src_info.to_si_factor / dst_info.to_si_factor)
    return factor, src_info, dst_info


def pint_convert_float(value: float, src_unit: str, dst_unit: str) -> float:
    """Reference numeric conversion via Pint strictly for independent verification."""
    src_n = normalize_unit_text(src_unit)
    dst_n = normalize_unit_text(dst_unit)
    q = _UREG.Quantity(value, src_n)
    return float(q.to(dst_n).magnitude)


def is_base_si_unit_str(unit_str: str) -> bool:
    """Return True if a unit string is already an SI base or canonical derived SI unit."""
    s = unit_str.strip()
    return s in {
        "m",
        "kg",
        "s",
        "A",
        "K",
        "mol",
        "cd",
        "N",
        "J",
        "Pa",
        "W",
        "Hz",
        "C",
        "V",
        "Ω",
        "F",
        "H",
        "T",
        "Wb",
        "m/s",
        "m/s^2",
        "m^2",
        "m^3",
        "kg/m^3",
        "rad",
        "rad/s",
        "1",
    }
