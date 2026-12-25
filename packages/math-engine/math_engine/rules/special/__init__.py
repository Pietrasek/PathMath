"""Special functions rule pack (Sprint 07: Gamma, Beta, Bessel, erf/erfc, Riemann zeta)."""

from __future__ import annotations

from math_engine.rules.base import BaseRule
from math_engine.rules.special.bessel import BesselRule
from math_engine.rules.special.beta import BetaIntegralRule, BetaRule
from math_engine.rules.special.erf_gaussian import ErfGaussianRule
from math_engine.rules.special.gamma import GammaIntegralRule, GammaRule
from math_engine.rules.special.zeta import ZetaRule


def build_special_rules() -> list[BaseRule]:
    return [
        GammaIntegralRule(),
        GammaRule(),
        BetaIntegralRule(),
        BetaRule(),
        ErfGaussianRule(),
        BesselRule(),
        ZetaRule(),
    ]


__all__ = [
    "BesselRule",
    "BetaIntegralRule",
    "BetaRule",
    "ErfGaussianRule",
    "GammaIntegralRule",
    "GammaRule",
    "ZetaRule",
    "build_special_rules",
]
