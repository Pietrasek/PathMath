"""Unit tests for exact rational DimVector7, SI expansions, and offset temperature rules."""

from __future__ import annotations

from fractions import Fraction

import pytest
import sympy as sp

from math_engine.physics.dimensions import (
    DIM_ACCEL,
    DIM_ENERGY,
    DIM_FORCE,
    DIM_LENGTH,
    DIM_MASS,
    DIM_SPEED,
    DIM_TIME,
    DimVector7,
    preferred_si_unit,
)
from math_engine.physics.offset_temps import (
    convert_temperature_exact,
    validate_offset_temp_op,
)
from math_engine.rules.base import DimensionalRuleError


def test_dimvector7_arithmetic_and_schema() -> None:
    assert DIM_LENGTH / DIM_TIME == DIM_SPEED
    assert DIM_SPEED / DIM_TIME == DIM_ACCEL
    assert DIM_MASS * DIM_ACCEL == DIM_FORCE
    assert DIM_FORCE * DIM_LENGTH == DIM_ENERGY
    assert (DIM_LENGTH**2) ** Fraction(1, 2) == DIM_LENGTH
    assert preferred_si_unit(DIM_FORCE) == "N"
    assert preferred_si_unit(DIM_ENERGY) == "J"

    schema = DIM_SPEED.to_schema()
    assert schema.L == 1 and schema.T == -1 and schema.M == 0
    assert DIM_FORCE.to_latex() == "[L^{1} M^{1} T^{-2}]"
    assert DimVector7().is_dimensionless()


def test_offset_temp_exact_conversions_and_guards() -> None:
    val_k, _ = convert_temperature_exact(sp.Integer(20), "°C", "K")
    assert sp.simplify(val_k - sp.Rational(29315, 100)) == 0

    val_neg, _ = convert_temperature_exact(sp.Integer(-40), "°C", "°F")
    assert val_neg == sp.Integer(-40)

    val_k_neg, _ = convert_temperature_exact(sp.Integer(-40), "°C", "K")
    assert sp.simplify(val_k_neg - sp.Rational(23315, 100)) == 0

    val_c, _ = convert_temperature_exact(sp.Integer(212), "°F", "°C")
    assert val_c == sp.Integer(100)

    with pytest.raises(DimensionalRuleError) as exc_mul:
        validate_offset_temp_op("*", "20 °C", "°C", True, "2", "1", False)
    assert exc_mul.value.code == "OFFSET_TEMP_INVALID_OP"

    with pytest.raises(DimensionalRuleError) as exc_add:
        validate_offset_temp_op("+", "20 °C", "°C", True, "10 °C", "°C", True)
    assert exc_add.value.code == "OFFSET_TEMP_INVALID_OP"

    with pytest.raises(DimensionalRuleError) as exc_pow:
        validate_offset_temp_op(
            "^", "20 °C", "°C", True, "2", "1", False, rhs_exponent=sp.Integer(2)
        )
    assert exc_pow.value.code == "OFFSET_TEMP_INVALID_OP"
