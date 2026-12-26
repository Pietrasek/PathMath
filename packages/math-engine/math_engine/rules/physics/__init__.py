"""Physics core and thematic calculator rule packs (Sprints 09-10)."""

from __future__ import annotations

from math_engine.rules.base import BaseRule
from math_engine.rules.physics.calculators import build_physics_calculator_rules
from math_engine.rules.physics.curvilinear_ops import CurvilinearVectorOpRule
from math_engine.rules.physics.dimensional_check import DimensionalCheckRule
from math_engine.rules.physics.formula_solver import PhysicsFormulaSolverRule
from math_engine.rules.physics.units_convert import UnitConvertRule


def build_physics_rules() -> list[BaseRule]:
    return [
        *build_physics_calculator_rules(),
        UnitConvertRule(),
        PhysicsFormulaSolverRule(),
        CurvilinearVectorOpRule(),
        DimensionalCheckRule(),
    ]


__all__ = ["build_physics_rules"]
