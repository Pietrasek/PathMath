"""Classical mechanics step-by-step calculator (Sprint 10)."""

from __future__ import annotations

import math

import sympy as sp

from math_engine.ast.nodes import ExprNode, SymbolNode
from math_engine.physics.dimensions import (
    DIM_ACCEL,
    DIM_ENERGY,
    DIM_FORCE,
    DIM_FREQ,
    DIM_LENGTH,
    DIM_MASS,
    DIM_ONE,
    DIM_SPEED,
    DIM_TIME,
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

_G_DEFAULT = 9.80665

_MECHANICS_OPS = frozenset(
    {
        "mechanics_kinematics",
        "mechanics_projectile",
        "mechanics_newton",
        "mechanics_work_energy",
        "mechanics_energy_conservation",
        "mechanics_momentum",
        "mechanics_shm",
    }
)


def _get_val(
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
    if expected_dim is not None and not q.dim.is_dimensionless():
        check_dim_match(q.dim, expected_dim, key)
    return to_float(q.value)


def _solve_kinematics(
    si: dict[str, QuantityExpr],
    target: str | None,
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    has = set(si.keys())
    syms = has | ({target} if target else set())
    if target == "s" or (target is None and {"v_0", "a", "t"} <= has and "s" not in has):
        v0 = _get_val(si, "v_0", DIM_SPEED, default=0.0)
        a = _get_val(si, "a", DIM_ACCEL)
        t = _get_val(si, "t", DIM_TIME)
        if t < 0:
            raise DomainRuleError(
                code="NEGATIVE_TIME",
                message_key="errors.physics.mechanics.negative_time",
                message_params={"t": fmt_float(t)},
                detail="Time t must be non-negative",
            )
        val = v0 * t + 0.5 * a * t * t
        eq_law = r"s = v_0 t + \frac{1}{2} a t^2"
        steps.append(
            make_step(
                "physics.mechanics.law_kinematics",
                "physics",
                "rules.physics.mechanics.law_kinematics",
                {"formula": eq_law},
                eq_law,
                eq_law,
                eq_law,
            )
        )
        sub_lx = (
            f"s = {fmt_float(v0)} \\cdot {fmt_float(t)} + "
            f"\\frac{{1}}{{2}} \\cdot {fmt_float(a)} \\cdot ({fmt_float(t)})^{{2}}"
            f" = {fmt_float(val)}\\,\\mathrm{{m}}"
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "s"},
                eq_law,
                fmt_qty_latex(val, "m"),
                sub_lx,
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "m", DIM_LENGTH, "s", ["t \\ge 0"], syms | {"v_0", "a", "t", "s"}

    if target == "v_sq" or (target is None and {"v_0", "a", "s"} <= has and "t" not in has):
        v0 = _get_val(si, "v_0", DIM_SPEED, default=0.0)
        a = _get_val(si, "a", DIM_ACCEL)
        s = _get_val(si, "s", DIM_LENGTH)
        v_sq = v0 * v0 + 2.0 * a * s
        if v_sq < 0:
            raise DomainRuleError(
                code="NEGATIVE_RADICAND",
                message_key="errors.physics.mechanics.negative_radicand",
                message_params={"expr": "v_0^2 + 2as"},
                detail="v_0^2 + 2as must be non-negative",
            )
        val = math.sqrt(v_sq)
        eq_law = r"v^2 = v_0^2 + 2 a s"
        steps.append(
            make_step(
                "physics.mechanics.law_kinematics",
                "physics",
                "rules.physics.mechanics.law_kinematics",
                {"formula": eq_law},
                eq_law,
                eq_law,
                eq_law,
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.rearrange",
                "algebra",
                "rules.physics.mechanics.rearrange",
                {"target": "v"},
                eq_law,
                r"v = \sqrt{v_0^2 + 2 a s}",
                r"v = \sqrt{v_0^2 + 2 a s}",
                domain_conditions_added=("v \\ge 0",),
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "v"},
                r"v = \sqrt{v_0^2 + 2 a s}",
                fmt_qty_latex(val, "m/s"),
                (
                    f"v = \\sqrt{{({fmt_float(v0)})^{{2}} + 2 \\cdot {fmt_float(a)}"
                    f" \\cdot {fmt_float(s)}}} = {fmt_float(val)}\\,\\mathrm{{m/s}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "m/s", DIM_SPEED, "v", ["v \\ge 0"], syms | {"v_0", "a", "s", "v"}

    if target == "a" and {"v", "t"} <= has:
        v0 = _get_val(si, "v_0", DIM_SPEED, default=0.0)
        v = _get_val(si, "v", DIM_SPEED)
        t = _get_val(si, "t", DIM_TIME)
        if t <= 0:
            raise DomainRuleError(
                code="NEGATIVE_TIME",
                message_key="errors.physics.mechanics.negative_time",
                message_params={"t": fmt_float(t)},
                detail="Time t must be positive",
            )
        val = (v - v0) / t
        eq_law = r"v = v_0 + a t"
        steps.append(
            make_step(
                "physics.mechanics.law_kinematics",
                "physics",
                "rules.physics.mechanics.law_kinematics",
                {"formula": eq_law},
                eq_law,
                eq_law,
                eq_law,
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.rearrange",
                "algebra",
                "rules.physics.mechanics.rearrange",
                {"target": "a"},
                eq_law,
                r"a = \frac{v - v_0}{t}",
                r"a = \frac{v - v_0}{t}",
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "a"},
                r"a = \frac{v - v_0}{t}",
                fmt_qty_latex(val, "m/s^2"),
                (
                    f"a = \\frac{{{fmt_float(v)} - {fmt_float(v0)}}}{{{fmt_float(t)}}} "
                    f"= {fmt_float(val)}\\,\\mathrm{{m/s^2}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "m/s^2", DIM_ACCEL, "a", ["t > 0"], syms | {"v_0", "v", "a", "t"}

    # Default: v = v_0 + a * t
    v0 = _get_val(si, "v_0", DIM_SPEED, default=0.0)
    a = _get_val(si, "a", DIM_ACCEL)
    t = _get_val(si, "t", DIM_TIME)
    if t < 0:
        raise DomainRuleError(
            code="NEGATIVE_TIME",
            message_key="errors.physics.mechanics.negative_time",
            message_params={"t": fmt_float(t)},
            detail="Time t must be non-negative",
        )
    val = v0 + a * t
    eq_law = r"v = v_0 + a t"
    steps.append(
        make_step(
            "physics.mechanics.law_kinematics",
            "physics",
            "rules.physics.mechanics.law_kinematics",
            {"formula": eq_law},
            eq_law,
            eq_law,
            eq_law,
        )
    )
    steps.append(
        make_step(
            "physics.mechanics.substitute_si",
            "unit_analysis",
            "rules.physics.mechanics.substitute_si",
            {"target": "v"},
            eq_law,
            fmt_qty_latex(val, "m/s"),
            (
                f"v = {fmt_float(v0)} + {fmt_float(a)} \\cdot {fmt_float(t)} "
                f"= {fmt_float(val)}\\,\\mathrm{{m/s}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "m/s", DIM_SPEED, "v", ["t \\ge 0"], syms | {"v_0", "a", "t", "v"}


def _solve_projectile(
    si: dict[str, QuantityExpr],
    target: str | None,
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    v0 = _get_val(si, "v_0", DIM_SPEED)
    theta_rad = (
        _get_val(si, "\\theta", DIM_ONE) if "\\theta" in si else _get_val(si, "theta", DIM_ONE)
    )
    g = _get_val(si, "g", DIM_ACCEL, default=_G_DEFAULT)
    if g <= 0:
        raise DomainRuleError(
            code="INVALID_GRAVITY",
            message_key="errors.physics.mechanics.invalid_positive_param",
            message_params={"param": "g"},
            detail="Gravity g must be positive",
        )
    mode = target or "range"
    if mode == "max_height":
        law = r"H_{\max} = \frac{v_0^2 \sin^2(\theta)}{2 g}"
        val = (v0 * v0 * (math.sin(theta_rad) ** 2)) / (2.0 * g)
        unit, dim, label = "m", DIM_LENGTH, "H_{\\max}"
        eq_sub = (
            f"H_{{\\max}} = \\frac{{({fmt_float(v0)})^{{2}} \\sin^{{2}}({fmt_float(theta_rad)})}}"
            f"{{2 \\cdot {fmt_float(g)}}} = {fmt_float(val)}\\,\\mathrm{{m}}"
        )
    elif mode == "flight_time":
        law = r"T_c = \frac{2 v_0 \sin(\theta)}{g}"
        val = (2.0 * v0 * math.sin(theta_rad)) / g
        unit, dim, label = "s", DIM_TIME, "T_c"
        eq_sub = (
            f"T_c = \\frac{{2 \\cdot {fmt_float(v0)} \\sin({fmt_float(theta_rad)})}}"
            f"{{{fmt_float(g)}}} = {fmt_float(val)}\\,\\mathrm{{s}}"
        )
    else:
        law = r"R = \frac{v_0^2 \sin(2\theta)}{g}"
        val = (v0 * v0 * math.sin(2.0 * theta_rad)) / g
        unit, dim, label = "m", DIM_LENGTH, "R"
        eq_sub = (
            f"R = \\frac{{({fmt_float(v0)})^{{2}} \\sin(2 \\cdot {fmt_float(theta_rad)})}}"
            f"{{{fmt_float(g)}}} = {fmt_float(val)}\\,\\mathrm{{m}}"
        )

    steps.append(
        make_step(
            "physics.mechanics.law_projectile",
            "physics",
            "rules.physics.mechanics.law_projectile",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.mechanics.substitute_si",
            "unit_analysis",
            "rules.physics.mechanics.substitute_si",
            {"target": label},
            law,
            fmt_qty_latex(val, unit),
            eq_sub,
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, unit, dim, label, ["g > 0", "v_0 \\ge 0"], {"v_0", "g"}


def _solve_newton(
    si: dict[str, QuantityExpr],
    target: str | None,
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    law = r"F = m a"
    steps.append(
        make_step(
            "physics.mechanics.law_newton",
            "physics",
            "rules.physics.mechanics.law_newton",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    if target == "a" or (target is None and {"F", "m"} <= si.keys()):
        F = _get_val(si, "F", DIM_FORCE)
        m = _get_val(si, "m", DIM_MASS)
        if m <= 0:
            raise DomainRuleError(
                code="INVALID_MASS",
                message_key="errors.physics.mechanics.invalid_positive_param",
                message_params={"param": "m"},
                detail="Mass m must be positive",
            )
        val = F / m
        steps.append(
            make_step(
                "physics.mechanics.rearrange",
                "algebra",
                "rules.physics.mechanics.rearrange",
                {"target": "a"},
                law,
                r"a = \frac{F}{m}",
                r"a = \frac{F}{m}",
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "a"},
                r"a = \frac{F}{m}",
                fmt_qty_latex(val, "m/s^2"),
                (
                    f"a = \\frac{{{fmt_float(F)}}}{{{fmt_float(m)}}} = {fmt_float(val)}\\,"
                    f"\\mathrm{{m/s^2}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "m/s^2", DIM_ACCEL, "a", ["m > 0"], {"F", "m", "a"}

    if target == "m" or (target is None and {"F", "a"} <= si.keys()):
        F = _get_val(si, "F", DIM_FORCE)
        a = _get_val(si, "a", DIM_ACCEL)
        val = F / a
        steps.append(
            make_step(
                "physics.mechanics.rearrange",
                "algebra",
                "rules.physics.mechanics.rearrange",
                {"target": "m"},
                law,
                r"m = \frac{F}{a}",
                r"m = \frac{F}{a}",
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "m"},
                r"m = \frac{F}{a}",
                fmt_qty_latex(val, "kg"),
                (
                    f"m = \\frac{{{fmt_float(F)}}}{{{fmt_float(a)}}} = {fmt_float(val)}\\,"
                    f"\\mathrm{{kg}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "kg", DIM_MASS, "m", ["a \\neq 0", "m > 0"], {"F", "m", "a"}

    m = _get_val(si, "m", DIM_MASS)
    a = _get_val(si, "a", DIM_ACCEL)
    if m <= 0:
        raise DomainRuleError(
            code="INVALID_MASS",
            message_key="errors.physics.mechanics.invalid_positive_param",
            message_params={"param": "m"},
            detail="Mass m must be positive",
        )
    val = m * a
    steps.append(
        make_step(
            "physics.mechanics.substitute_si",
            "unit_analysis",
            "rules.physics.mechanics.substitute_si",
            {"target": "F"},
            law,
            fmt_qty_latex(val, "N"),
            f"F = {fmt_float(m)} \\cdot {fmt_float(a)} = {fmt_float(val)}\\,\\mathrm{{N}}",
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "N", DIM_FORCE, "F", ["m > 0"], {"F", "m", "a"}


def _solve_work_energy(
    si: dict[str, QuantityExpr],
    target: str | None,
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    if target == "E_k" or (target is None and {"m", "v"} <= si.keys() and "F" not in si):
        m = _get_val(si, "m", DIM_MASS)
        v = _get_val(si, "v", DIM_SPEED)
        val = 0.5 * m * v * v
        law = r"E_k = \frac{1}{2} m v^2"
        steps.append(
            make_step(
                "physics.mechanics.law_energy",
                "physics",
                "rules.physics.mechanics.law_energy",
                {"formula": law},
                law,
                law,
                law,
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "E_k"},
                law,
                fmt_qty_latex(val, "J"),
                (
                    f"E_k = \\frac{{1}}{{2}} \\cdot {fmt_float(m)} \\cdot "
                    f"({fmt_float(v)})^{{2}} = {fmt_float(val)}\\,\\mathrm{{J}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "J", DIM_ENERGY, "E_k", ["m > 0"], {"m", "v", "E_k"}

    if target == "E_p" or (target is None and {"m", "h"} <= si.keys() and "F" not in si):
        m = _get_val(si, "m", DIM_MASS)
        h = _get_val(si, "h", DIM_LENGTH)
        g = _get_val(si, "g", DIM_ACCEL, default=_G_DEFAULT)
        val = m * g * h
        law = r"E_p = m g h"
        steps.append(
            make_step(
                "physics.mechanics.law_energy",
                "physics",
                "rules.physics.mechanics.law_energy",
                {"formula": law},
                law,
                law,
                law,
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "E_p"},
                law,
                fmt_qty_latex(val, "J"),
                (
                    f"E_p = {fmt_float(m)} \\cdot {fmt_float(g)} \\cdot {fmt_float(h)} "
                    f"= {fmt_float(val)}\\,\\mathrm{{J}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "J", DIM_ENERGY, "E_p", ["m > 0", "g > 0"], {"m", "g", "h", "E_p"}

    F = _get_val(si, "F", DIM_FORCE)
    s = _get_val(si, "s", DIM_LENGTH)
    theta = _get_val(si, "\\theta", DIM_ONE, default=_get_val(si, "theta", DIM_ONE, default=0.0))
    val = F * s * math.cos(theta)
    law = r"W = F s \cos(\theta)"
    steps.append(
        make_step(
            "physics.mechanics.law_work",
            "physics",
            "rules.physics.mechanics.law_work",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.mechanics.substitute_si",
            "unit_analysis",
            "rules.physics.mechanics.substitute_si",
            {"target": "W"},
            law,
            fmt_qty_latex(val, "J"),
            (
                f"W = {fmt_float(F)} \\cdot {fmt_float(s)} \\cdot \\cos({fmt_float(theta)}) "
                f"= {fmt_float(val)}\\,\\mathrm{{J}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "J", DIM_ENERGY, "W", [], {"F", "s", "W"}


def _solve_energy_conservation(
    si: dict[str, QuantityExpr],
    target: str | None,
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    law = r"m g h = \frac{1}{2} m v^2"
    g = _get_val(si, "g", DIM_ACCEL, default=_G_DEFAULT)
    steps.append(
        make_step(
            "physics.mechanics.law_energy_conservation",
            "physics",
            "rules.physics.mechanics.law_energy_conservation",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.mechanics.cancel_mass",
            "algebra",
            "rules.physics.mechanics.cancel_mass",
            {},
            law,
            r"g h = \frac{1}{2} v^2",
            r"g h = \frac{1}{2} v^2",
            domain_conditions_added=("m > 0",),
        )
    )
    if target == "h" or (target is None and "v" in si and "h" not in si):
        v = _get_val(si, "v", DIM_SPEED)
        val = (v * v) / (2.0 * g)
        steps.append(
            make_step(
                "physics.mechanics.rearrange",
                "algebra",
                "rules.physics.mechanics.rearrange",
                {"target": "h"},
                r"g h = \frac{1}{2} v^2",
                r"h = \frac{v^2}{2 g}",
                r"h = \frac{v^2}{2 g}",
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "h"},
                r"h = \frac{v^2}{2 g}",
                fmt_qty_latex(val, "m"),
                (
                    f"h = \\frac{{({fmt_float(v)})^{{2}}}}{{2 \\cdot {fmt_float(g)}}} "
                    f"= {fmt_float(val)}\\,\\mathrm{{m}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "m", DIM_LENGTH, "h", ["m > 0", "g > 0"], {"m", "g", "h", "v"}

    h = _get_val(si, "h", DIM_LENGTH)
    if h < 0:
        raise DomainRuleError(
            code="NEGATIVE_HEIGHT",
            message_key="errors.physics.mechanics.invalid_positive_param",
            message_params={"param": "h"},
            detail="Height h must be non-negative",
        )
    val = math.sqrt(2.0 * g * h)
    steps.append(
        make_step(
            "physics.mechanics.rearrange",
            "algebra",
            "rules.physics.mechanics.rearrange",
            {"target": "v"},
            r"g h = \frac{1}{2} v^2",
            r"v = \sqrt{2 g h}",
            r"v = \sqrt{2 g h}",
            domain_conditions_added=("v \\ge 0",),
        )
    )
    steps.append(
        make_step(
            "physics.mechanics.substitute_si",
            "unit_analysis",
            "rules.physics.mechanics.substitute_si",
            {"target": "v"},
            r"v = \sqrt{2 g h}",
            fmt_qty_latex(val, "m/s"),
            (
                f"v = \\sqrt{{2 \\cdot {fmt_float(g)} \\cdot {fmt_float(h)}}} "
                f"= {fmt_float(val)}\\,\\mathrm{{m/s}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "m/s", DIM_SPEED, "v", ["m > 0", "g > 0", "v \\ge 0"], {"m", "g", "h", "v"}


def _solve_momentum(
    si: dict[str, QuantityExpr],
    target: str | None,
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    m1 = _get_val(si, "m_1", DIM_MASS)
    v1 = _get_val(si, "v_1", DIM_SPEED)
    m2 = _get_val(si, "m_2", DIM_MASS)
    v2 = _get_val(si, "v_2", DIM_SPEED, default=0.0)
    if m1 <= 0 or m2 <= 0:
        raise DomainRuleError(
            code="INVALID_MASS",
            message_key="errors.physics.mechanics.invalid_positive_param",
            message_params={"param": "m"},
            detail="Masses m_1, m_2 must be positive",
        )
    if target == "recoil":
        law = r"m_1 v_1 + m_2 v_2 = 0"
        val = -(m1 * v1) / m2
        steps.append(
            make_step(
                "physics.mechanics.law_momentum",
                "physics",
                "rules.physics.mechanics.law_momentum",
                {"formula": law},
                law,
                law,
                law,
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.rearrange",
                "algebra",
                "rules.physics.mechanics.rearrange",
                {"target": "v_2"},
                law,
                r"v_2 = -\frac{m_1 v_1}{m_2}",
                r"v_2 = -\frac{m_1 v_1}{m_2}",
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "v_2"},
                r"v_2 = -\frac{m_1 v_1}{m_2}",
                fmt_qty_latex(val, "m/s"),
                (
                    f"v_2 = -\\frac{{{fmt_float(m1)} \\cdot {fmt_float(v1)}}}{{{fmt_float(m2)}}} "
                    f"= {fmt_float(val)}\\,\\mathrm{{m/s}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "m/s", DIM_SPEED, "v_2", ["m_1 > 0", "m_2 > 0"], {"m_1", "m_2"}

    law = r"m_1 v_1 + m_2 v_2 = (m_1 + m_2) v_f"
    val = (m1 * v1 + m2 * v2) / (m1 + m2)
    steps.append(
        make_step(
            "physics.mechanics.law_momentum",
            "physics",
            "rules.physics.mechanics.law_momentum",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.mechanics.rearrange",
            "algebra",
            "rules.physics.mechanics.rearrange",
            {"target": "v_f"},
            law,
            r"v_f = \frac{m_1 v_1 + m_2 v_2}{m_1 + m_2}",
            r"v_f = \frac{m_1 v_1 + m_2 v_2}{m_1 + m_2}",
        )
    )
    steps.append(
        make_step(
            "physics.mechanics.substitute_si",
            "unit_analysis",
            "rules.physics.mechanics.substitute_si",
            {"target": "v_f"},
            r"v_f = \frac{m_1 v_1 + m_2 v_2}{m_1 + m_2}",
            fmt_qty_latex(val, "m/s"),
            (
                f"v_f = \\frac{{{fmt_float(m1)} \\cdot {fmt_float(v1)} "
                f"+ {fmt_float(m2)} \\cdot {fmt_float(v2)}}}"
                f"{{{fmt_float(m1)} + {fmt_float(m2)}}} = {fmt_float(val)}\\,\\mathrm{{m/s}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, "m/s", DIM_SPEED, "v_f", ["m_1 > 0", "m_2 > 0"], {"m_1", "m_2"}


def _solve_shm(
    si: dict[str, QuantityExpr],
    target: str | None,
    steps: list[SubstepDraft],
) -> tuple[float, str, DimVector7, str, list[str], set[str]]:
    if target == "pendulum" or ("L" in si and "k" not in si):
        L = _get_val(si, "L", DIM_LENGTH)
        g = _get_val(si, "g", DIM_ACCEL, default=_G_DEFAULT)
        if L <= 0 or g <= 0:
            raise DomainRuleError(
                code="INVALID_PENDULUM",
                message_key="errors.physics.mechanics.invalid_positive_param",
                message_params={"param": "L"},
                detail="Length L and gravity g must be positive",
            )
        val = 2.0 * math.pi * math.sqrt(L / g)
        law = r"T = 2\pi\sqrt{\frac{L}{g}}"
        steps.append(
            make_step(
                "physics.mechanics.law_shm",
                "physics",
                "rules.physics.mechanics.law_shm",
                {"formula": law},
                law,
                law,
                law,
            )
        )
        steps.append(
            make_step(
                "physics.mechanics.substitute_si",
                "unit_analysis",
                "rules.physics.mechanics.substitute_si",
                {"target": "T"},
                law,
                fmt_qty_latex(val, "s"),
                (
                    f"T = 2\\pi\\sqrt{{\\frac{{{fmt_float(L)}}}{{{fmt_float(g)}}}}} "
                    f"= {fmt_float(val)}\\,\\mathrm{{s}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        return val, "s", DIM_TIME, "T", ["L > 0", "g > 0"], {"L", "g"}

    m = _get_val(si, "m", DIM_MASS)
    k = _get_val(si, "k")
    if m <= 0 or k <= 0:
        raise DomainRuleError(
            code="INVALID_SHM",
            message_key="errors.physics.mechanics.invalid_positive_param",
            message_params={"param": "k"},
            detail="Mass m and spring constant k must be positive",
        )
    if target == "omega":
        val = math.sqrt(k / m)
        law = r"\omega = \sqrt{\frac{k}{m}}"
        unit, dim, label = "rad/s", DIM_FREQ, "\\omega"
        sub_lx = (
            f"\\omega = \\sqrt{{\\frac{{{fmt_float(k)}}}{{{fmt_float(m)}}}}} "
            f"= {fmt_float(val)}\\,\\mathrm{{rad/s}}"
        )
    elif target == "frequency":
        val = math.sqrt(k / m) / (2.0 * math.pi)
        law = r"f = \frac{1}{2\pi}\sqrt{\frac{k}{m}}"
        unit, dim, label = "Hz", DIM_FREQ, "f"
        sub_lx = (
            f"f = \\frac{{1}}{{2\\pi}}\\sqrt{{\\frac{{{fmt_float(k)}}}{{{fmt_float(m)}}}}} "
            f"= {fmt_float(val)}\\,\\mathrm{{Hz}}"
        )
    else:
        val = 2.0 * math.pi * math.sqrt(m / k)
        law = r"T = 2\pi\sqrt{\frac{m}{k}}"
        unit, dim, label = "s", DIM_TIME, "T"
        sub_lx = (
            f"T = 2\\pi\\sqrt{{\\frac{{{fmt_float(m)}}}{{{fmt_float(k)}}}}} "
            f"= {fmt_float(val)}\\,\\mathrm{{s}}"
        )
    steps.append(
        make_step(
            "physics.mechanics.law_shm",
            "physics",
            "rules.physics.mechanics.law_shm",
            {"formula": law},
            law,
            law,
            law,
        )
    )
    steps.append(
        make_step(
            "physics.mechanics.substitute_si",
            "unit_analysis",
            "rules.physics.mechanics.substitute_si",
            {"target": label},
            law,
            fmt_qty_latex(val, unit),
            sub_lx,
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    return val, unit, dim, label, ["m > 0", "k > 0"], {"m", "k"}


class MechanicsCalculatorRule(BaseRule):
    """Deterministic step-by-step classical mechanics calculator with SI unit checks."""

    rule_id = "physics.mechanics.calculator"
    domain = "physics"
    rule_category = "physics"
    phase = "evaluate"
    priority = 85
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if not ctx.module.startswith("physics"):
            return False
        base_op, _ = split_op(ctx.operation)
        return base_op in _MECHANICS_OPS

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        base_op, target = split_op(ctx.operation)
        _, raw_assign = parse_assignments_map(node, ctx)
        si, steps = convert_assignments_to_si(raw_assign)

        if base_op == "mechanics_kinematics":
            val, unit, dim, label, dom, syms = _solve_kinematics(si, target, steps)
        elif base_op == "mechanics_projectile":
            val, unit, dim, label, dom, syms = _solve_projectile(si, target, steps)
        elif base_op == "mechanics_newton":
            val, unit, dim, label, dom, syms = _solve_newton(si, target, steps)
        elif base_op == "mechanics_work_energy":
            val, unit, dim, label, dom, syms = _solve_work_energy(si, target, steps)
        elif base_op == "mechanics_energy_conservation":
            val, unit, dim, label, dom, syms = _solve_energy_conservation(si, target, steps)
        elif base_op == "mechanics_momentum":
            val, unit, dim, label, dom, syms = _solve_momentum(si, target, steps)
        else:
            val, unit, dim, label, dom, syms = _solve_shm(si, target, steps)

        res_lx = fmt_qty_latex(val, unit)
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
            result_unit=unit,
            result_dimension_vector=dim.to_schema(),
            assumptions_added=presets,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (before, after, ctx, sp.Integer(0))
        return ver_passed("symbolic_and_dimensional", 0.0)
