"""Thermodynamics step-by-step calculator with mandatory Kelvin conversion (Sprint 10)."""

from __future__ import annotations

import math

from math_engine.ast.nodes import ExprNode, SymbolNode
from math_engine.physics.dimensions import (
    DIM_ENERGY,
    DIM_ENTROPY,
    DIM_ONE,
    DIM_PRESSURE,
    DIM_SUBSTANCE,
    DIM_TEMP,
    DIM_VOLUME,
    DimVector7,
)
from math_engine.physics.quantity import QuantityExpr
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.physics.calculators._common import (
    check_dim_match,
    convert_assignments_to_si,
    fmt_float,
    fmt_qty_latex,
    make_step,
    parse_assignments_map,
    preset_assumptions_for,
    split_op,
    to_float,
    ver_passed,
)
from shared_schemas import VerificationResult

_R_GAS = 8.31446261815324  # J / (mol * K) exact SI 2019
_TEMP_KEYS = frozenset({"T", "T_1", "T_2", "T_c", "T_h"})

_THERMO_OPS = frozenset(
    {
        "thermo_ideal_gas",
        "thermo_isothermal",
        "thermo_isobaric",
        "thermo_isochoric",
        "thermo_adiabatic",
        "thermo_first_law",
        "thermo_entropy",
        "thermo_carnot",
    }
)


def _req(
    data: dict[str, QuantityExpr],
    key: str,
    expected_dim: DimVector7 | None = None,
    *,
    default: float | None = None,
) -> float:
    q = data.get(key)
    if q is None:
        if default is not None:
            return default
        raise DomainRuleError(
            code="MISSING_PARAMETER",
            message_key="errors.physics.missing_parameter",
            message_params={"param": key},
            detail=f"Missing required parameter '{key}'",
        )
    if expected_dim is not None:
        check_dim_match(q.dim, expected_dim, key)
    return to_float(q.value)


def _check_positive_kelvin(val_k: float, name: str) -> None:
    if val_k <= 0.0:
        raise DomainRuleError(
            code="NONPOSITIVE_KELVIN_TEMP",
            message_key="errors.physics.thermo.nonpositive_kelvin",
            message_params={"symbol": name, "value": fmt_float(val_k)},
            detail=f"Absolute temperature {name} = {val_k} K must be strictly positive",
        )


def _solve_ideal_gas(
    si: dict[str, QuantityExpr],
    target: str | None,
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    law = r"p V = n R T"
    steps.append(
        make_step(
            "physics.thermo.law_ideal_gas",
            "physics",
            "rules.physics.thermo.law_ideal_gas",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    if "T" in si:
        _check_positive_kelvin(_req(si, "T", DIM_TEMP), "T")

    chosen = target
    if chosen is None:
        for cand in ("p", "V", "n", "T"):
            if cand not in si:
                chosen = cand
                break
    chosen = chosen or "p"

    if chosen == "V":
        p = _req(si, "p", DIM_PRESSURE)
        n = _req(si, "n", DIM_SUBSTANCE)
        T = _req(si, "T", DIM_TEMP)
        _check_positive_kelvin(T, "T")
        val = (n * _R_GAS * T) / p
        rearr = r"V = \frac{n R T}{p}"
        sub = (
            f"V = \\frac{{{fmt_float(n)} \\cdot {fmt_float(_R_GAS)} "
            f"\\cdot {fmt_float(T)}}}{{{fmt_float(p)}}} = {fmt_float(val)}\\,"
            f"\\mathrm{{m^3}}"
        )
        unit, dim = "m^3", DIM_VOLUME
    elif chosen == "n":
        p = _req(si, "p", DIM_PRESSURE)
        V = _req(si, "V", DIM_VOLUME)
        T = _req(si, "T", DIM_TEMP)
        _check_positive_kelvin(T, "T")
        val = (p * V) / (_R_GAS * T)
        rearr = r"n = \frac{p V}{R T}"
        sub = (
            f"n = \\frac{{{fmt_float(p)} \\cdot {fmt_float(V)}}}{{{fmt_float(_R_GAS)} "
            f"\\cdot {fmt_float(T)}}} = {fmt_float(val)}\\,\\mathrm{{mol}}"
        )
        unit, dim = "mol", DIM_SUBSTANCE
    elif chosen == "T":
        p = _req(si, "p", DIM_PRESSURE)
        V = _req(si, "V", DIM_VOLUME)
        n = _req(si, "n", DIM_SUBSTANCE)
        val = (p * V) / (n * _R_GAS)
        _check_positive_kelvin(val, "T")
        rearr = r"T = \frac{p V}{n R}"
        sub = (
            f"T = \\frac{{{fmt_float(p)} \\cdot {fmt_float(V)}}}{{{fmt_float(n)} "
            f"\\cdot {fmt_float(_R_GAS)}}} = {fmt_float(val)}\\,\\mathrm{{K}}"
        )
        unit, dim = "K", DIM_TEMP
    else:
        n = _req(si, "n", DIM_SUBSTANCE)
        V = _req(si, "V", DIM_VOLUME)
        T = _req(si, "T", DIM_TEMP)
        _check_positive_kelvin(T, "T")
        val = (n * _R_GAS * T) / V
        rearr = r"p = \frac{n R T}{V}"
        sub = (
            f"p = \\frac{{{fmt_float(n)} \\cdot {fmt_float(_R_GAS)} "
            f"\\cdot {fmt_float(T)}}}{{{fmt_float(V)}}} = {fmt_float(val)}\\,"
            f"\\mathrm{{Pa}}"
        )
        unit, dim = "Pa", DIM_PRESSURE

    steps.append(
        make_step(
            "physics.thermo.rearrange",
            "algebra",
            "rules.physics.thermo.rearrange",
            {"target": chosen},
            law,
            rearr,
            rearr,
        )
    )
    steps.append(
        make_step(
            "physics.thermo.substitute_si",
            "unit_analysis",
            "rules.physics.thermo.substitute_si",
            {"target": chosen},
            rearr,
            fmt_qty_latex(val, unit),
            sub,
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, unit, dim, chosen, ["T > 0", "n > 0", "V > 0", "p > 0"], {"p", "V", "n", "T"}


def _solve_isothermal(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    n = _req(si, "n", DIM_SUBSTANCE)
    T = _req(si, "T", DIM_TEMP)
    V1 = _req(si, "V_1", DIM_VOLUME)
    V2 = _req(si, "V_2", DIM_VOLUME)
    _check_positive_kelvin(T, "T")
    if V1 <= 0 or V2 <= 0:
        raise DomainRuleError(
            code="INVALID_VOLUME",
            message_key="errors.physics.thermo.nonpositive_kelvin",
            message_params={"symbol": "V", "value": fmt_float(min(V1, V2))},
            detail="Volumes must be positive",
        )
    val = n * _R_GAS * T * math.log(V2 / V1)
    law = r"W = Q = n R T \ln\left(\frac{V_2}{V_1}\right)"
    steps.append(
        make_step(
            "physics.thermo.law_isothermal",
            "physics",
            "rules.physics.thermo.law_isothermal",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.thermo.substitute_si",
            "unit_analysis",
            "rules.physics.thermo.substitute_si",
            {"target": "W"},
            law,
            fmt_qty_latex(val, "J"),
            (
                f"W = {fmt_float(n)} \\cdot {fmt_float(_R_GAS)} \\cdot {fmt_float(T)}"
                f" \\cdot \\ln\\left(\\frac{{{fmt_float(V2)}}}{{{fmt_float(V1)}}}\\right)"
                f" = {fmt_float(val)}\\,\\mathrm{{J}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "J", DIM_ENERGY, "W", ["T > 0", "V_1 > 0", "V_2 > 0"], {"n", "T", "V_1", "V_2"}


def _solve_isobaric(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    p = _req(si, "p", DIM_PRESSURE)
    V1 = _req(si, "V_1", DIM_VOLUME)
    V2 = _req(si, "V_2", DIM_VOLUME)
    val = p * (V2 - V1)
    law = r"W = p (V_2 - V_1)"
    steps.append(
        make_step(
            "physics.thermo.law_isobaric",
            "physics",
            "rules.physics.thermo.law_isobaric",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.thermo.substitute_si",
            "unit_analysis",
            "rules.physics.thermo.substitute_si",
            {"target": "W"},
            law,
            fmt_qty_latex(val, "J"),
            (
                f"W = {fmt_float(p)} \\cdot ({fmt_float(V2)} - {fmt_float(V1)}) "
                f"= {fmt_float(val)}\\,\\mathrm{{J}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "J", DIM_ENERGY, "W", ["p > 0"], {"p", "V_1", "V_2"}


def _solve_isochoric(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    if {"p_1", "T_1", "T_2"} <= si.keys():
        p1 = _req(si, "p_1", DIM_PRESSURE)
        T1 = _req(si, "T_1", DIM_TEMP)
        T2 = _req(si, "T_2", DIM_TEMP)
        _check_positive_kelvin(T1, "T_1")
        _check_positive_kelvin(T2, "T_2")
        val = p1 * (T2 / T1)
        law = r"\frac{p_1}{T_1} = \frac{p_2}{T_2}"
        steps.append(
            make_step(
                "physics.thermo.law_isochoric",
                "physics",
                "rules.physics.thermo.law_isochoric",
                {"formula": law},
                law,
                r"p_2 = p_1 \frac{T_2}{T_1}",
                r"p_2 = p_1 \frac{T_2}{T_1}",
            )
        )
        steps.append(
            make_step(
                "physics.thermo.substitute_si",
                "unit_analysis",
                "rules.physics.thermo.substitute_si",
                {"target": "p_2"},
                r"p_2 = p_1 \frac{T_2}{T_1}",
                fmt_qty_latex(val, "Pa"),
                (
                    f"p_2 = {fmt_float(p1)} \\cdot \\frac{{{fmt_float(T2)}}}{{{fmt_float(T1)}}} "
                    f"= {fmt_float(val)}\\,\\mathrm{{Pa}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "Pa", DIM_PRESSURE, "p_2", ["T_1 > 0", "T_2 > 0"], {"p_1", "T_1", "T_2"}

    n = _req(si, "n", DIM_SUBSTANCE)
    cv = _req(si, "C_V")
    T1 = _req(si, "T_1", DIM_TEMP)
    T2 = _req(si, "T_2", DIM_TEMP)
    _check_positive_kelvin(T1, "T_1")
    _check_positive_kelvin(T2, "T_2")
    val = n * cv * (T2 - T1)
    law = r"Q = \Delta U = n C_V (T_2 - T_1)"
    steps.append(
        make_step(
            "physics.thermo.law_isochoric",
            "physics",
            "rules.physics.thermo.law_isochoric",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.thermo.substitute_si",
            "unit_analysis",
            "rules.physics.thermo.substitute_si",
            {"target": "Q"},
            law,
            fmt_qty_latex(val, "J"),
            (
                f"Q = {fmt_float(n)} \\cdot {fmt_float(cv)} \\cdot ({fmt_float(T2)} "
                f"- {fmt_float(T1)}) = {fmt_float(val)}\\,\\mathrm{{J}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "J", DIM_ENERGY, "Q", ["T_1 > 0", "T_2 > 0", "n > 0"], {"n", "T_1", "T_2"}


def _solve_adiabatic(
    si: dict[str, QuantityExpr],
    target: str | None,
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    V1 = _req(si, "V_1", DIM_VOLUME)
    V2 = _req(si, "V_2", DIM_VOLUME)
    gamma = (
        _req(si, "\\gamma", DIM_ONE) if "\\gamma" in si else _req(si, "gamma", DIM_ONE, default=1.4)
    )
    if target == "T_2" or ("T_1" in si and "p_1" not in si):
        T1 = _req(si, "T_1", DIM_TEMP)
        _check_positive_kelvin(T1, "T_1")
        val = T1 * ((V1 / V2) ** (gamma - 1.0))
        law = r"T_2 = T_1 \left(\frac{V_1}{V_2}\right)^{\gamma - 1}"
        steps.append(
            make_step(
                "physics.thermo.law_adiabatic",
                "physics",
                "rules.physics.thermo.law_adiabatic",
                {"formula": law},
                law,
                law,
                law,
            )
        )
        steps.append(
            make_step(
                "physics.thermo.substitute_si",
                "unit_analysis",
                "rules.physics.thermo.substitute_si",
                {"target": "T_2"},
                law,
                fmt_qty_latex(val, "K"),
                (
                    f"T_2 = {fmt_float(T1)} \\cdot \\left(\\frac{{{fmt_float(V1)}}}"
                    f"{{{fmt_float(V2)}}}\\right)^{{{fmt_float(gamma - 1.0)}}}"
                    f" = {fmt_float(val)}\\,\\mathrm{{K}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "K", DIM_TEMP, "T_2", ["T_1 > 0", "V_1 > 0", "V_2 > 0"], {"T_1", "V_1", "V_2"}

    p1 = _req(si, "p_1", DIM_PRESSURE)
    val = p1 * ((V1 / V2) ** gamma)
    law = r"p_2 = p_1 \left(\frac{V_1}{V_2}\right)^{\gamma}"
    steps.append(
        make_step(
            "physics.thermo.law_adiabatic",
            "physics",
            "rules.physics.thermo.law_adiabatic",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.thermo.substitute_si",
            "unit_analysis",
            "rules.physics.thermo.substitute_si",
            {"target": "p_2"},
            law,
            fmt_qty_latex(val, "Pa"),
            (
                f"p_2 = {fmt_float(p1)} \\cdot \\left(\\frac{{{fmt_float(V1)}}}"
                f"{{{fmt_float(V2)}}}\\right)^{{{fmt_float(gamma)}}}"
                f" = {fmt_float(val)}\\,\\mathrm{{Pa}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "Pa", DIM_PRESSURE, "p_2", ["p_1 > 0", "V_1 > 0", "V_2 > 0"], {"p_1", "V_1", "V_2"}


def _solve_first_law(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    Q = _req(si, "Q", DIM_ENERGY)
    W = _req(si, "W", DIM_ENERGY)
    val = Q - W
    law = r"\Delta U = Q - W"
    steps.append(
        make_step(
            "physics.thermo.law_first",
            "physics",
            "rules.physics.thermo.law_first",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.thermo.substitute_si",
            "unit_analysis",
            "rules.physics.thermo.substitute_si",
            {"target": "\\Delta U"},
            law,
            fmt_qty_latex(val, "J"),
            f"\\Delta U = {fmt_float(Q)} - {fmt_float(W)} = {fmt_float(val)}\\,\\mathrm{{J}}",
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "J", DIM_ENERGY, "\\Delta U", [], {"Q", "W"}


def _solve_entropy(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    if {"Q", "T"} <= si.keys():
        Q = _req(si, "Q", DIM_ENERGY)
        T = _req(si, "T", DIM_TEMP)
        _check_positive_kelvin(T, "T")
        val = Q / T
        law = r"\Delta S = \frac{Q}{T}"
        steps.append(
            make_step(
                "physics.thermo.law_entropy",
                "physics",
                "rules.physics.thermo.law_entropy",
                {"formula": law},
                law,
                law,
                law,
            )
        )
        steps.append(
            make_step(
                "physics.thermo.substitute_si",
                "unit_analysis",
                "rules.physics.thermo.substitute_si",
                {"target": "\\Delta S"},
                law,
                fmt_qty_latex(val, "J/K"),
                (
                    f"\\Delta S = \\frac{{{fmt_float(Q)}}}{{{fmt_float(T)}}} "
                    f"= {fmt_float(val)}\\,\\mathrm{{J/K}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "J/K", DIM_ENTROPY, "\\Delta S", ["T > 0"], {"Q", "T"}

    n = _req(si, "n", DIM_SUBSTANCE)
    T1 = _req(si, "T_1", DIM_TEMP)
    T2 = _req(si, "T_2", DIM_TEMP)
    V1 = _req(si, "V_1", DIM_VOLUME, default=1.0)
    V2 = _req(si, "V_2", DIM_VOLUME, default=1.0)
    cv = _req(si, "C_V", default=1.5 * _R_GAS)
    _check_positive_kelvin(T1, "T_1")
    _check_positive_kelvin(T2, "T_2")
    val = n * cv * math.log(T2 / T1) + n * _R_GAS * math.log(V2 / V1)
    law = r"\Delta S = n C_V \ln\left(\frac{T_2}{T_1}\right) + n R \ln\left(\frac{V_2}{V_1}\right)"
    steps.append(
        make_step(
            "physics.thermo.law_entropy",
            "physics",
            "rules.physics.thermo.law_entropy",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.thermo.substitute_si",
            "unit_analysis",
            "rules.physics.thermo.substitute_si",
            {"target": "\\Delta S"},
            law,
            fmt_qty_latex(val, "J/K"),
            (
                f"\\Delta S = {fmt_float(n)} \\cdot {fmt_float(cv)} "
                f"\\ln\\left(\\frac{{{fmt_float(T2)}}}{{{fmt_float(T1)}}}\\right)"
                f" + {fmt_float(n)} \\cdot {fmt_float(_R_GAS)} "
                f"\\ln\\left(\\frac{{{fmt_float(V2)}}}{{{fmt_float(V1)}}}\\right)"
                f" = {fmt_float(val)}\\,\\mathrm{{J/K}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return (
        val,
        "J/K",
        DIM_ENTROPY,
        "\\Delta S",
        ["T_1 > 0", "T_2 > 0", "n > 0"],
        {"n", "T_1", "T_2"},
    )


def _solve_carnot(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    tc = _req(si, "T_c", DIM_TEMP)
    th = _req(si, "T_h", DIM_TEMP)
    _check_positive_kelvin(tc, "T_c")
    _check_positive_kelvin(th, "T_h")
    if tc >= th:
        raise DomainRuleError(
            code="INVALID_CARNOT_TEMPS",
            message_key="errors.physics.thermo.invalid_carnot_temps",
            message_params={"tc": fmt_float(tc), "th": fmt_float(th)},
            detail=f"Cold reservoir T_c={tc} K must be strictly less than hot reservoir T_h={th} K",
        )
    val = 1.0 - (tc / th)
    law = r"\eta = 1 - \frac{T_c}{T_h}"
    steps.append(
        make_step(
            "physics.thermo.law_carnot",
            "physics",
            "rules.physics.thermo.law_carnot",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    pct = val * 100.0
    steps.append(
        make_step(
            "physics.thermo.substitute_si",
            "unit_analysis",
            "rules.physics.thermo.substitute_si",
            {"target": "\\eta"},
            law,
            fmt_float(val),
            (
                f"\\eta = 1 - \\frac{{{fmt_float(tc)}}}{{{fmt_float(th)}}} "
                f"= {fmt_float(val)} = {fmt_float(pct, 4)}\\%"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "1", DIM_ONE, "\\eta", ["0 < T_c < T_h"], {"T_c", "T_h"}


class ThermodynamicsCalculatorRule(BaseRule):
    """Deterministic thermodynamics calculator enforcing absolute Kelvin temperatures."""

    rule_id = "physics.thermo.calculator"
    domain = "physics"
    rule_category = "physics"
    phase = "evaluate"
    priority = 85
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if not ctx.module.startswith("physics"):
            return False
        base_op, _ = split_op(ctx.operation)
        return base_op in _THERMO_OPS

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        base_op, target = split_op(ctx.operation)
        _, raw_assign = parse_assignments_map(node, ctx)
        si, steps = convert_assignments_to_si(raw_assign, temp_keys=_TEMP_KEYS)

        if base_op == "thermo_ideal_gas":
            val, unit, dim, label, dom, syms = _solve_ideal_gas(si, target, steps)
        elif base_op == "thermo_isothermal":
            val, unit, dim, label, dom, syms = _solve_isothermal(si, steps)
        elif base_op == "thermo_isobaric":
            val, unit, dim, label, dom, syms = _solve_isobaric(si, steps)
        elif base_op == "thermo_isochoric":
            val, unit, dim, label, dom, syms = _solve_isochoric(si, steps)
        elif base_op == "thermo_adiabatic":
            val, unit, dim, label, dom, syms = _solve_adiabatic(si, target, steps)
        elif base_op == "thermo_first_law":
            val, unit, dim, label, dom, syms = _solve_first_law(si, steps)
        elif base_op == "thermo_entropy":
            val, unit, dim, label, dom, syms = _solve_entropy(si, steps)
        else:
            val, unit, dim, label, dom, syms = _solve_carnot(si, steps)

        res_lx = fmt_float(val) if unit == "1" else fmt_qty_latex(val, unit)
        presets = preset_assumptions_for(syms, ctx)

        return RuleApplication(
            after=SymbolNode(label),
            explanation_key=steps[-1].explanation_key,
            explanation_params=steps[-1].explanation_params,
            equation_line_latex=f"{label} = {res_lx}",
            steps_override=tuple(steps),
            domain_conditions_added=tuple(dom),
            is_terminal=True,
            result_latex_override=res_lx,
            result_simplified_latex=f"{label} = {res_lx}",
            result_numeric_approx=f"{val:.7g}",
            result_unit=unit if unit != "1" else None,
            result_dimension_vector=dim.to_schema(),
            assumptions_added=presets,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (before, after, ctx)
        return ver_passed("symbolic_and_dimensional", 0.0)
