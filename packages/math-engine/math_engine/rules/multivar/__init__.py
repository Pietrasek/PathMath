"""Multivariable differentiation and vector operator rule pack (Sprint 05)."""

from __future__ import annotations

from math_engine.rules.base import BaseRule
from math_engine.rules.multivar.curl import CurlRule
from math_engine.rules.multivar.divergence import DivergenceRule
from math_engine.rules.multivar.gradient import GradientRule
from math_engine.rules.multivar.hessian_extrema import HessianExtremaRule
from math_engine.rules.multivar.integrals import build_multivar_integral_rules
from math_engine.rules.multivar.jacobian import JacobianRule
from math_engine.rules.multivar.partial_derivatives import PartialDerivativeRule
from math_engine.rules.multivar.taylor_multivar import TaylorMultivarRule


def build_multivar_rules() -> list[BaseRule]:
    return [
        PartialDerivativeRule(),
        GradientRule(),
        DivergenceRule(),
        CurlRule(),
        JacobianRule(),
        HessianExtremaRule(),
        TaylorMultivarRule(),
        *build_multivar_integral_rules(),
    ]


__all__ = [
    "CurlRule",
    "DivergenceRule",
    "GradientRule",
    "HessianExtremaRule",
    "JacobianRule",
    "PartialDerivativeRule",
    "TaylorMultivarRule",
    "build_multivar_rules",
]
