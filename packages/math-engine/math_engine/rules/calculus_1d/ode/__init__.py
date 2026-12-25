"""Sprint 04 ODE rule pack (1st order, 2nd order constant coeffs, variation of params, IVP)."""

from math_engine.rules.base import BaseRule
from math_engine.rules.calculus_1d.ode.bernoulli import OdeBernoulliRule
from math_engine.rules.calculus_1d.ode.exact import OdeExactRule
from math_engine.rules.calculus_1d.ode.ivp import OdeIvpRule
from math_engine.rules.calculus_1d.ode.linear_first import OdeLinearFirstOrderRule
from math_engine.rules.calculus_1d.ode.second_order_const import OdeSecondOrderConstRule
from math_engine.rules.calculus_1d.ode.separable import OdeSeparableRule
from math_engine.rules.calculus_1d.ode.variation_of_params import OdeVariationOfParamsRule


def build_ode_rules() -> list[BaseRule]:
    return [
        OdeIvpRule(),
        OdeExactRule(),
        OdeSecondOrderConstRule(),
        OdeLinearFirstOrderRule(),
        OdeSeparableRule(),
        OdeBernoulliRule(),
        OdeVariationOfParamsRule(),
    ]


__all__ = ["build_ode_rules"]
