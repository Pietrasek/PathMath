"""Exact rational 7-base SI dimensional vector, presets, and unit formatters."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from shared_schemas import AssumptionItem, DimensionVector

_DIM_NAMES: tuple[str, ...] = ("L", "M", "T", "I", "Theta", "N", "J")
_LATEX_DIM_LABELS: dict[str, str] = {
    "L": "L",
    "M": "M",
    "T": "T",
    "I": "I",
    "Theta": "\\Theta",
    "N": "N",
    "J": "J",
}
_BASE_SI_UNITS: dict[str, str] = {
    "L": "m",
    "M": "kg",
    "T": "s",
    "I": "A",
    "Theta": "K",
    "N": "mol",
    "J": "cd",
}


def _to_frac(val: Fraction | int | float) -> Fraction:
    if isinstance(val, Fraction):
        return val
    if isinstance(val, int):
        return Fraction(val)
    return Fraction(val).limit_denominator(10**6)


@dataclass(frozen=True, slots=True)
class DimVector7:
    """Exact exponents of the 7 SI base dimensions [L, M, T, I, Theta, N, J]."""

    L: Fraction = Fraction(0)
    M: Fraction = Fraction(0)
    T: Fraction = Fraction(0)
    I: Fraction = Fraction(0)  # noqa: E741 (SI electric current dimension)
    Theta: Fraction = Fraction(0)
    N: Fraction = Fraction(0)
    J: Fraction = Fraction(0)

    def as_tuple(self) -> tuple[Fraction, ...]:
        return (self.L, self.M, self.T, self.I, self.Theta, self.N, self.J)

    @classmethod
    def from_mapping(cls, **kwargs: Fraction | int | float) -> DimVector7:
        return cls(
            L=_to_frac(kwargs.get("L", 0)),
            M=_to_frac(kwargs.get("M", 0)),
            T=_to_frac(kwargs.get("T", 0)),
            I=_to_frac(kwargs.get("I", 0)),
            Theta=_to_frac(kwargs.get("Theta", 0)),
            N=_to_frac(kwargs.get("N", 0)),
            J=_to_frac(kwargs.get("J", 0)),
        )

    @classmethod
    def from_pint_dimensionality(cls, dimensionality: Any) -> DimVector7:
        """Convert a Pint UnitsContainer dimensionality into an exact DimVector7."""
        mapping = {
            "[length]": "L",
            "[mass]": "M",
            "[time]": "T",
            "[current]": "I",
            "[temperature]": "Theta",
            "[substance]": "N",
            "[luminosity]": "J",
        }
        vals: dict[str, Fraction] = {name: Fraction(0) for name in _DIM_NAMES}
        for key, exp in dimensionality.items():
            dim_name = mapping.get(str(key))
            if dim_name is not None:
                vals[dim_name] += _to_frac(exp)
        return cls(**vals)

    def is_dimensionless(self) -> bool:
        return all(exp == 0 for exp in self.as_tuple())

    def __mul__(self, other: DimVector7) -> DimVector7:
        return DimVector7(
            L=self.L + other.L,
            M=self.M + other.M,
            T=self.T + other.T,
            I=self.I + other.I,
            Theta=self.Theta + other.Theta,
            N=self.N + other.N,
            J=self.J + other.J,
        )

    def __truediv__(self, other: DimVector7) -> DimVector7:
        return DimVector7(
            L=self.L - other.L,
            M=self.M - other.M,
            T=self.T - other.T,
            I=self.I - other.I,
            Theta=self.Theta - other.Theta,
            N=self.N - other.N,
            J=self.J - other.J,
        )

    def __pow__(self, exponent: Fraction | int) -> DimVector7:
        exp = _to_frac(exponent)
        return DimVector7(
            L=self.L * exp,
            M=self.M * exp,
            T=self.T * exp,
            I=self.I * exp,
            Theta=self.Theta * exp,
            N=self.N * exp,
            J=self.J * exp,
        )

    def to_schema(self) -> DimensionVector:
        def _num(f: Fraction) -> int | float:
            return int(f) if f.denominator == 1 else float(f)

        return DimensionVector(
            L=_num(self.L),
            M=_num(self.M),
            T=_num(self.T),
            I=_num(self.I),
            Theta=_num(self.Theta),
            N=_num(self.N),
            J=_num(self.J),
        )

    def to_latex(self) -> str:
        parts: list[str] = []
        for name, exp in zip(_DIM_NAMES, self.as_tuple(), strict=True):
            if exp == 0:
                continue
            exp_str = (
                str(exp.numerator) if exp.denominator == 1 else f"{exp.numerator}/{exp.denominator}"
            )
            parts.append(f"{_LATEX_DIM_LABELS[name]}^{{{exp_str}}}")
        if not parts:
            return "[1]"
        return f"[{' '.join(parts)}]"

    def to_base_si_latex(self) -> str:
        num_parts: list[str] = []
        den_parts: list[str] = []
        for name, exp in zip(_DIM_NAMES, self.as_tuple(), strict=True):
            if exp == 0:
                continue
            base = _BASE_SI_UNITS[name]
            abs_e = abs(exp)
            e_str = (
                ""
                if abs_e == 1
                else f"^{{{abs_e.numerator}}}"
                if abs_e.denominator == 1
                else f"^{{{abs_e.numerator}/{abs_e.denominator}}}"
            )
            token = f"\\mathrm{{{base}}}{e_str}"
            if exp > 0:
                num_parts.append(token)
            else:
                den_parts.append(token)
        if not num_parts and not den_parts:
            return "1"
        if not den_parts:
            return " \\cdot ".join(num_parts)
        num_s = " \\cdot ".join(num_parts) if num_parts else "1"
        den_s = " \\cdot ".join(den_parts)
        return f"\\frac{{{num_s}}}{{{den_s}}}"


DIM_ONE = DimVector7()
DIM_LENGTH = DimVector7.from_mapping(L=1)
DIM_AREA = DimVector7.from_mapping(L=2)
DIM_VOLUME = DimVector7.from_mapping(L=3)
DIM_MASS = DimVector7.from_mapping(M=1)
DIM_TIME = DimVector7.from_mapping(T=1)
DIM_CURRENT = DimVector7.from_mapping(I=1)
DIM_TEMP = DimVector7.from_mapping(Theta=1)
DIM_SUBSTANCE = DimVector7.from_mapping(N=1)
DIM_LUMINOSITY = DimVector7.from_mapping(J=1)
DIM_SPEED = DimVector7.from_mapping(L=1, T=-1)
DIM_ACCEL = DimVector7.from_mapping(L=1, T=-2)
DIM_FREQ = DimVector7.from_mapping(T=-1)
DIM_FORCE = DimVector7.from_mapping(M=1, L=1, T=-2)
DIM_ENERGY = DimVector7.from_mapping(M=1, L=2, T=-2)
DIM_POWER = DimVector7.from_mapping(M=1, L=2, T=-3)
DIM_PRESSURE = DimVector7.from_mapping(M=1, L=-1, T=-2)
DIM_DENSITY = DimVector7.from_mapping(M=1, L=-3)
DIM_CHARGE = DimVector7.from_mapping(I=1, T=1)
DIM_VOLTAGE = DimVector7.from_mapping(M=1, L=2, T=-3, I=-1)
DIM_RESISTANCE = DimVector7.from_mapping(M=1, L=2, T=-3, I=-2)
DIM_CAPACITANCE = DimVector7.from_mapping(M=-1, L=-2, T=4, I=2)
DIM_INDUCTANCE = DimVector7.from_mapping(M=1, L=2, T=-2, I=-2)
DIM_MAG_FIELD = DimVector7.from_mapping(M=1, T=-2, I=-1)
DIM_MAG_FLUX = DimVector7.from_mapping(M=1, L=2, T=-2, I=-1)
DIM_MOMENTUM = DimVector7.from_mapping(M=1, L=1, T=-1)
DIM_ACTION = DimVector7.from_mapping(M=1, L=2, T=-1)
DIM_ENTROPY = DimVector7.from_mapping(M=1, L=2, T=-2, Theta=-1)
DIM_MOLAR_HEAT_CAP = DimVector7.from_mapping(M=1, L=2, T=-2, N=-1, Theta=-1)
DIM_SPRING_CONST = DimVector7.from_mapping(M=1, T=-2)

DERIVED_SI_EXPANSIONS: dict[str, tuple[DimVector7, str]] = {
    "N": (DIM_FORCE, r"\mathrm{kg\cdot m/s^{2}}"),
    "J": (DIM_ENERGY, r"\mathrm{kg\cdot m^{2}/s^{2}}"),
    "Pa": (DIM_PRESSURE, r"\mathrm{kg/(m\cdot s^{2})}"),
    "W": (DIM_POWER, r"\mathrm{kg\cdot m^{2}/s^{3}}"),
    "Hz": (DIM_FREQ, r"\mathrm{1/s}"),
    "C": (DIM_CHARGE, r"\mathrm{A\cdot s}"),
    "V": (DIM_VOLTAGE, r"\mathrm{kg\cdot m^{2}/(A\cdot s^{3})}"),
    "Ω": (DIM_RESISTANCE, r"\mathrm{kg\cdot m^{2}/(A^{2}\cdot s^{3})}"),
    "ohm": (DIM_RESISTANCE, r"\mathrm{kg\cdot m^{2}/(A^{2}\cdot s^{3})}"),
    "F": (DIM_CAPACITANCE, r"\mathrm{A^{2}\cdot s^{4}/(kg\cdot m^{2})}"),
    "H": (DIM_INDUCTANCE, r"\mathrm{kg\cdot m^{2}/(A^{2}\cdot s^{2})}"),
    "T": (DIM_MAG_FIELD, r"\mathrm{kg/(A\cdot s^{2})}"),
    "Wb": (DIM_MAG_FLUX, r"\mathrm{kg\cdot m^{2}/(A\cdot s^{2})}"),
}

_PREFERRED_UNIT_MAP: dict[DimVector7, str] = {
    DIM_ONE: "1",
    DIM_LENGTH: "m",
    DIM_AREA: "m^2",
    DIM_VOLUME: "m^3",
    DIM_MASS: "kg",
    DIM_TIME: "s",
    DIM_CURRENT: "A",
    DIM_TEMP: "K",
    DIM_SUBSTANCE: "mol",
    DIM_LUMINOSITY: "cd",
    DIM_SPEED: "m/s",
    DIM_ACCEL: "m/s^2",
    DIM_FREQ: "1/s",
    DIM_FORCE: "N",
    DIM_ENERGY: "J",
    DIM_POWER: "W",
    DIM_PRESSURE: "Pa",
    DIM_DENSITY: "kg/m^3",
    DIM_CHARGE: "C",
    DIM_VOLTAGE: "V",
    DIM_RESISTANCE: "Ω",
    DIM_CAPACITANCE: "F",
    DIM_INDUCTANCE: "H",
    DIM_MAG_FIELD: "T",
    DIM_MAG_FLUX: "Wb",
    DIM_MOMENTUM: "kg·m/s",
    DIM_ACTION: "J·s",
    DIM_ENTROPY: "J/K",
    DIM_MOLAR_HEAT_CAP: "J/(mol·K)",
    DIM_SPRING_CONST: "N/m",
}


def format_si_unit_from_dim(dim: DimVector7) -> str:
    """Format a DimVector7 as a plain SI base unit string (e.g. 'kg·m^2/s^2')."""
    if dim.is_dimensionless():
        return "1"
    num_parts: list[str] = []
    den_parts: list[str] = []
    for name, exp in zip(_DIM_NAMES, dim.as_tuple(), strict=True):
        if exp == 0:
            continue
        base = _BASE_SI_UNITS[name]
        abs_e = abs(exp)
        e_str = (
            ""
            if abs_e == 1
            else f"^{abs_e.numerator}"
            if abs_e.denominator == 1
            else f"^{abs_e.numerator}/{abs_e.denominator}"
        )
        token = f"{base}{e_str}"
        if exp > 0:
            num_parts.append(token)
        else:
            den_parts.append(token)
    num_s = "·".join(num_parts) if num_parts else "1"
    if not den_parts:
        return num_s
    den_s = "·".join(den_parts) if len(den_parts) == 1 else f"({'·'.join(den_parts)})"
    return f"{num_s}/{den_s}"


def preferred_si_unit(dim: DimVector7) -> str:
    """Return canonical derived or base SI unit string for a given DimVector7."""
    return _PREFERRED_UNIT_MAP.get(dim, format_si_unit_from_dim(dim))


def format_unit_latex(unit: str) -> str:
    """Render a unit string cleanly as LaTeX \\mathrm{...}."""
    if not unit or unit == "1":
        return ""
    if unit == "Ω":
        return r"\mathrm{\Omega}"
    cleaned = unit.replace("·", r"\cdot ")
    return f"\\mathrm{{{cleaned}}}"


PHYSICAL_ASSUMPTION_PRESETS: dict[str, tuple[str, str]] = {
    "m": ("gt", "0"),
    "m_1": ("gt", "0"),
    "m_2": ("gt", "0"),
    "M": ("gt", "0"),
    "t": ("ge", "0"),
    "T": ("gt", "0"),
    "T_1": ("gt", "0"),
    "T_2": ("gt", "0"),
    "T_c": ("gt", "0"),
    "T_h": ("gt", "0"),
    "R": ("gt", "0"),
    "L": ("gt", "0"),
    "C": ("gt", "0"),
    "k": ("gt", "0"),
    "g": ("gt", "0"),
    "G": ("gt", "0"),
    "c": ("gt", "0"),
    "h": ("gt", "0"),
    "\\hbar": ("gt", "0"),
    "E_k": ("ge", "0"),
    "v": ("ge", "0"),
    "r": ("gt", "0"),
    "\\rho": ("gt", "0"),
    "\\omega": ("gt", "0"),
    "\\omega_0": ("gt", "0"),
    "f": ("gt", "0"),
    "f_0": ("gt", "0"),
    "A": ("gt", "0"),
    "V": ("gt", "0"),
    "V_1": ("gt", "0"),
    "V_2": ("gt", "0"),
    "P": ("gt", "0"),
    "p": ("gt", "0"),
    "p_1": ("gt", "0"),
    "p_2": ("gt", "0"),
    "n": ("gt", "0"),
}


def get_physical_presets_for_symbols(
    symbols: set[str], existing: list[AssumptionItem]
) -> list[AssumptionItem]:
    """Return missing physical preset assumptions for symbols appearing in a formula."""
    covered = {a.symbol for a in existing}
    added: list[AssumptionItem] = []
    for sym in sorted(symbols):
        if sym in covered:
            continue
        preset = PHYSICAL_ASSUMPTION_PRESETS.get(sym)
        if preset is not None:
            pred, val = preset
            added.append(
                AssumptionItem(
                    symbol=sym,
                    predicate=pred,  # type: ignore[arg-type]
                    value=val,
                    source="physical_preset",
                )
            )
    return added


SYMBOL_DEFAULT_DIMENSIONS: dict[str, DimVector7] = {
    "F": DIM_FORCE,
    "m": DIM_MASS,
    "m_1": DIM_MASS,
    "m_2": DIM_MASS,
    "M": DIM_MASS,
    "a": DIM_ACCEL,
    "g": DIM_ACCEL,
    "v": DIM_SPEED,
    "v_0": DIM_SPEED,
    "v_1": DIM_SPEED,
    "v_2": DIM_SPEED,
    "v_f": DIM_SPEED,
    "u": DIM_SPEED,
    "c": DIM_SPEED,
    "t": DIM_TIME,
    "T": DIM_TEMP,
    "T_1": DIM_TEMP,
    "T_2": DIM_TEMP,
    "T_c": DIM_TEMP,
    "T_h": DIM_TEMP,
    "x": DIM_LENGTH,
    "s": DIM_LENGTH,
    "d": DIM_LENGTH,
    "h": DIM_LENGTH,
    "r": DIM_LENGTH,
    "L": DIM_LENGTH,
    "A": DIM_AREA,
    "V": DIM_VOLUME,
    "V_1": DIM_VOLUME,
    "V_2": DIM_VOLUME,
    "E": DIM_ENERGY,
    "E_k": DIM_ENERGY,
    "E_p": DIM_ENERGY,
    "W": DIM_ENERGY,
    "Q": DIM_ENERGY,
    "U": DIM_VOLTAGE,
    "S": DIM_ENTROPY,
    "C_V": DIM_MOLAR_HEAT_CAP,
    "C_p": DIM_MOLAR_HEAT_CAP,
    "k": DIM_SPRING_CONST,
    "P": DIM_POWER,
    "p": DIM_PRESSURE,
    "p_1": DIM_PRESSURE,
    "p_2": DIM_PRESSURE,
    "I": DIM_CURRENT,
    "R": DIM_RESISTANCE,
    "C": DIM_CAPACITANCE,
    "q": DIM_CHARGE,
    "\\rho": DIM_DENSITY,
    "\\omega": DIM_FREQ,
    "\\omega_0": DIM_FREQ,
    "f": DIM_FREQ,
    "f_0": DIM_FREQ,
    "n": DIM_SUBSTANCE,
    "\\hbar": DIM_ACTION,
}
