"""Unit tests for isolated Pint bridge and QuantityExpr dimensional checks."""

from __future__ import annotations

import pytest
import sympy as sp

from math_engine.context.assumptions import AssumptionContext
from math_engine.parser.builder import parse_latex
from math_engine.physics.pint_bridge import conversion_factor_exact, parse_unit_info
from math_engine.physics.quantity import evaluate_quantity_ast
from math_engine.rules.base import DimensionalRuleError, RuleContext
from shared_schemas import ConventionProfile


def _ctx() -> RuleContext:
    return RuleContext(
        assumptions=AssumptionContext(),
        conventions=ConventionProfile(),
        detail_level="detailed",
        module="physics_dimensional",
        operation="evaluate_with_units",
    )


def test_exact_unit_conversion_factors() -> None:
    fac_kmh, _, _ = conversion_factor_exact("km/h", "m/s")
    assert fac_kmh == sp.Rational(5, 18)

    fac_g, _, _ = conversion_factor_exact("g", "kg")
    assert fac_g == sp.Rational(1, 1000)

    fac_kj, _, _ = conversion_factor_exact("kJ", "J")
    assert fac_kj == sp.Integer(1000)

    u_uf = parse_unit_info("μ F")
    assert u_uf.si_unit == "F"
    assert u_uf.to_si_factor == sp.Rational(1, 10**6)


def test_incompatible_unit_conversion_raises() -> None:
    with pytest.raises(DimensionalRuleError) as exc:
        conversion_factor_exact("m", "s")
    assert exc.value.code == "DIMENSIONAL_MISMATCH_CONVERT"


def test_negative_offset_temp_folds_sign_before_conversion() -> None:
    ast_node = parse_latex(r"-40^\circ\mathrm{C}")
    q, _ = evaluate_quantity_ast(ast_node, _ctx())
    assert q.value == sp.Integer(-40)
    assert q.unit == "°C"
    assert q.is_offset_temp is True


def test_dimensionless_arg_required_and_dim_mismatch_add() -> None:
    with pytest.raises(DimensionalRuleError) as exc_exp:
        evaluate_quantity_ast(parse_latex(r"\exp(3\,\mathrm{s})"), _ctx())
    assert exc_exp.value.code == "DIMENSIONLESS_ARG_REQUIRED"

    with pytest.raises(DimensionalRuleError) as exc_add:
        evaluate_quantity_ast(
            parse_latex(r"10\,\mathrm{m/s} + 2\,\mathrm{m/s^2} \cdot (3\,\mathrm{s})^2"), _ctx()
        )
    assert exc_add.value.code == "DIMENSIONAL_MISMATCH_ADD"
    assert exc_add.value.operands is not None and len(exc_add.value.operands) == 2
