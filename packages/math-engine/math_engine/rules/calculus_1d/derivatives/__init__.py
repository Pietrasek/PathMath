"""Sprint 02 1D derivative rule pack."""

from math_engine.rules.base import BaseRule
from math_engine.rules.calculus_1d.derivatives.basic import (
    DerivativeConstantRule,
    DerivativeExponentialRule,
    DerivativeHyperbolicRule,
    DerivativeInverseTrigRule,
    DerivativeLnRule,
    DerivativeLogBaseRule,
    DerivativePowerRule,
    DerivativeTrigRule,
    DerivativeVariableRule,
)
from math_engine.rules.calculus_1d.derivatives.chain_rule import DerivativeChainRule
from math_engine.rules.calculus_1d.derivatives.higher_order import HigherOrderDerivativeRule
from math_engine.rules.calculus_1d.derivatives.implicit import ImplicitDerivativeRule
from math_engine.rules.calculus_1d.derivatives.linearity import (
    DerivativeConstantMultipleRule,
    DerivativeSumRule,
)
from math_engine.rules.calculus_1d.derivatives.logarithmic import LogarithmicDerivativeRule
from math_engine.rules.calculus_1d.derivatives.product_quotient import (
    DerivativeProductRule,
    DerivativeQuotientRule,
)


def build_derivative_rules() -> list[BaseRule]:
    return [
        HigherOrderDerivativeRule(),
        ImplicitDerivativeRule(),
        DerivativeSumRule(),
        DerivativeConstantMultipleRule(),
        DerivativeConstantRule(),
        DerivativeVariableRule(),
        DerivativePowerRule(),
        DerivativeExponentialRule(),
        DerivativeLnRule(),
        DerivativeLogBaseRule(),
        DerivativeTrigRule(),
        DerivativeInverseTrigRule(),
        DerivativeHyperbolicRule(),
        LogarithmicDerivativeRule(),
        DerivativeProductRule(),
        DerivativeQuotientRule(),
        DerivativeChainRule(),
    ]


__all__ = ["build_derivative_rules"]
