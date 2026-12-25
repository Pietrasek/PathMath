"""Sprint 02 symbolic algebra rule pack."""

from math_engine.rules.algebra.equations import (
    LinearEquationRule,
    QuadraticEquationRule,
    RationalEquationRule,
)
from math_engine.rules.algebra.expand_factor import (
    BinomialSquareExpandRule,
    DifferenceOfSquaresFactorRule,
    DistributiveExpandRule,
    QuadraticFactorRule,
)
from math_engine.rules.algebra.fractions import (
    CancelAlgebraicFractionRule,
    CommonDenominatorRule,
    FractionMultiplyRule,
    SimplifyFractionRule,
)
from math_engine.rules.algebra.inequalities import (
    LinearInequalityRule,
    QuadraticInequalityRule,
)
from math_engine.rules.algebra.logarithms import (
    LogChangeOfBaseRule,
    LogCombineRule,
    LogPowerRule,
    LogSpecialValuesRule,
)
from math_engine.rules.algebra.radicals import (
    RationalizeDenominatorRule,
    SimplifyRadicalRule,
)
from math_engine.rules.algebra.simplify import (
    CombineLikeTermsRule,
    ConstEvalRule,
    IdentityEliminationRule,
)
from math_engine.rules.base import BaseRule


def build_algebra_rules() -> list[BaseRule]:
    return [
        ConstEvalRule(),
        IdentityEliminationRule(),
        CombineLikeTermsRule(),
        BinomialSquareExpandRule(),
        DistributiveExpandRule(),
        DifferenceOfSquaresFactorRule(),
        QuadraticFactorRule(),
        SimplifyFractionRule(),
        CancelAlgebraicFractionRule(),
        CommonDenominatorRule(),
        FractionMultiplyRule(),
        SimplifyRadicalRule(),
        RationalizeDenominatorRule(),
        LogSpecialValuesRule(),
        LogPowerRule(),
        LogCombineRule(),
        LogChangeOfBaseRule(),
        LinearEquationRule(),
        QuadraticEquationRule(),
        RationalEquationRule(),
        LinearInequalityRule(),
        QuadraticInequalityRule(),
    ]


__all__ = [
    "BinomialSquareExpandRule",
    "CancelAlgebraicFractionRule",
    "CombineLikeTermsRule",
    "CommonDenominatorRule",
    "ConstEvalRule",
    "DifferenceOfSquaresFactorRule",
    "DistributiveExpandRule",
    "FractionMultiplyRule",
    "IdentityEliminationRule",
    "LinearEquationRule",
    "LinearInequalityRule",
    "LogChangeOfBaseRule",
    "LogCombineRule",
    "LogPowerRule",
    "LogSpecialValuesRule",
    "QuadraticEquationRule",
    "QuadraticFactorRule",
    "QuadraticInequalityRule",
    "RationalEquationRule",
    "RationalizeDenominatorRule",
    "SimplifyFractionRule",
    "SimplifyRadicalRule",
    "build_algebra_rules",
]
