"""Sprint 02 1D limit rule pack."""

from math_engine.rules.base import BaseRule
from math_engine.rules.calculus_1d.limits.direct_sub import DirectSubstitutionLimitRule
from math_engine.rules.calculus_1d.limits.indeterminate import (
    ConjugateLimitRule,
    FactorCancelLimitRule,
    HighestPowerLimitRule,
)
from math_engine.rules.calculus_1d.limits.lhopital import LHopitalRule
from math_engine.rules.calculus_1d.limits.local_taylor import LocalTaylorLimitRule
from math_engine.rules.calculus_1d.limits.one_sided import OneSidedLimitRule
from math_engine.rules.calculus_1d.limits.special_limits import (
    SpecialEulerLimitRule,
    SpecialLogExpLimitRule,
    SpecialTrigLimitRule,
)


def build_limit_rules() -> list[BaseRule]:
    return [
        SpecialTrigLimitRule(),
        SpecialEulerLimitRule(),
        SpecialLogExpLimitRule(),
        LocalTaylorLimitRule(),
        FactorCancelLimitRule(),
        ConjugateLimitRule(),
        HighestPowerLimitRule(),
        OneSidedLimitRule(),
        DirectSubstitutionLimitRule(),
        LHopitalRule(),
    ]


__all__ = ["build_limit_rules"]
