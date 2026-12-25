"""Multiple and line integral rules package (Sprint 06)."""

from __future__ import annotations

from math_engine.rules.base import BaseRule
from math_engine.rules.multivar.integrals.coord_cylindrical import CylindricalIntegralRule
from math_engine.rules.multivar.integrals.coord_polar import PolarIntegralRule
from math_engine.rules.multivar.integrals.coord_spherical import SphericalIntegralRule
from math_engine.rules.multivar.integrals.iterated_double import IteratedDoubleIntegralRule
from math_engine.rules.multivar.integrals.iterated_triple import IteratedTripleIntegralRule
from math_engine.rules.multivar.integrals.line_integral_scalar import LineIntegralScalarRule
from math_engine.rules.multivar.integrals.line_integral_vector import LineIntegralVectorRule


def build_multivar_integral_rules() -> list[BaseRule]:
    return [
        IteratedTripleIntegralRule(),
        CylindricalIntegralRule(),
        SphericalIntegralRule(),
        PolarIntegralRule(),
        IteratedDoubleIntegralRule(),
        LineIntegralScalarRule(),
        LineIntegralVectorRule(),
    ]


__all__ = [
    "CylindricalIntegralRule",
    "IteratedDoubleIntegralRule",
    "IteratedTripleIntegralRule",
    "LineIntegralScalarRule",
    "LineIntegralVectorRule",
    "PolarIntegralRule",
    "SphericalIntegralRule",
    "build_multivar_integral_rules",
]
