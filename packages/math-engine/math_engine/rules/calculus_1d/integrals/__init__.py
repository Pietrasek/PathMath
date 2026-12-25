"""Sprint 03 1D integration rule pack."""

from math_engine.rules.base import BaseRule
from math_engine.rules.calculus_1d.integrals.definite_newton_leibniz import NewtonLeibnizRule
from math_engine.rules.calculus_1d.integrals.improper import (
    ImproperIntegralRule,
    ImproperLimitEvalRule,
)
from math_engine.rules.calculus_1d.integrals.linearity import (
    IntegralConstantMultipleRule,
    IntegralSumRule,
)
from math_engine.rules.calculus_1d.integrals.partial_fractions import PartialFractionsRule
from math_engine.rules.calculus_1d.integrals.parts_liate import (
    CyclicIntegrationByPartsRule,
    IntegrationByPartsRule,
)
from math_engine.rules.calculus_1d.integrals.substitution import USubstitutionRule
from math_engine.rules.calculus_1d.integrals.table import (
    IntegralConstantRule,
    IntegralExponentialRule,
    IntegralInverseTrigTableRule,
    IntegralPowerRule,
    IntegralReciprocalRule,
    IntegralTrigRule,
)
from math_engine.rules.calculus_1d.integrals.trig_substitutions import (
    TrigPowerIdentityRule,
    TrigSubstitutionRule,
)
from math_engine.rules.calculus_1d.integrals.weierstrass import WeierstrassSubstitutionRule


def build_integral_rules() -> list[BaseRule]:
    return [
        ImproperIntegralRule(),
        ImproperLimitEvalRule(),
        IntegralSumRule(),
        IntegralConstantMultipleRule(),
        IntegralConstantRule(),
        IntegralPowerRule(),
        IntegralReciprocalRule(),
        IntegralExponentialRule(),
        IntegralTrigRule(),
        IntegralInverseTrigTableRule(),
        CyclicIntegrationByPartsRule(),
        TrigPowerIdentityRule(),
        USubstitutionRule(),
        IntegrationByPartsRule(),
        PartialFractionsRule(),
        TrigSubstitutionRule(),
        WeierstrassSubstitutionRule(),
        NewtonLeibnizRule(),
    ]


__all__ = ["build_integral_rules"]
