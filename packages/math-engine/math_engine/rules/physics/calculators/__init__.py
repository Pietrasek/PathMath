"""Sprint 10 thematic physics calculators."""

from __future__ import annotations

from math_engine.rules.base import BaseRule
from math_engine.rules.physics.calculators.mechanics import MechanicsCalculatorRule
from math_engine.rules.physics.calculators.quantum_1d import Quantum1DCalculatorRule
from math_engine.rules.physics.calculators.rlc_circuits import RlcCircuitCalculatorRule
from math_engine.rules.physics.calculators.thermodynamics import ThermodynamicsCalculatorRule


def build_physics_calculator_rules() -> list[BaseRule]:
    return [
        MechanicsCalculatorRule(),
        ThermodynamicsCalculatorRule(),
        RlcCircuitCalculatorRule(),
        Quantum1DCalculatorRule(),
    ]


__all__ = ["build_physics_calculator_rules"]
