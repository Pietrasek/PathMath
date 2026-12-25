"""Sprint 04 series rule pack (convergence tests, Taylor/Maclaurin, radius of convergence)."""

from math_engine.rules.base import BaseRule
from math_engine.rules.calculus_1d.series.convergence_tests import SeriesConvergenceRule
from math_engine.rules.calculus_1d.series.radius_of_convergence import RadiusOfConvergenceRule
from math_engine.rules.calculus_1d.series.taylor_maclaurin import TaylorMaclaurinRule


def build_series_rules() -> list[BaseRule]:
    return [
        TaylorMaclaurinRule(),
        SeriesConvergenceRule(),
        RadiusOfConvergenceRule(),
    ]


__all__ = ["build_series_rules"]
