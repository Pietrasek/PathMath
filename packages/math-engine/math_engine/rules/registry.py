"""RuleRegistry wiring Sprint 02 algebra, 1D limit, and 1D derivative rule packs."""

from __future__ import annotations

import hashlib

from math_engine.rules.algebra import (
    ConstEvalRule,
    SimplifyFractionRule,
    build_algebra_rules,
)
from math_engine.rules.algebra.matrices import build_matrix_rules
from math_engine.rules.base import BaseRule
from math_engine.rules.calculus_1d.derivatives import build_derivative_rules
from math_engine.rules.calculus_1d.integrals import build_integral_rules
from math_engine.rules.calculus_1d.limits import build_limit_rules
from math_engine.rules.calculus_1d.ode import build_ode_rules
from math_engine.rules.calculus_1d.series import build_series_rules
from math_engine.rules.multivar import build_multivar_rules
from math_engine.rules.physics import build_physics_rules
from math_engine.rules.special import build_special_rules
from math_engine.rules.transforms import build_transform_rules


class RuleRegistry:
    """Deterministically ordered registry of rewrite rules."""

    def __init__(self, rules: list[BaseRule] | None = None) -> None:
        self._rules: list[BaseRule] = []
        if rules:
            for rule in rules:
                self.register(rule)

    def register(self, rule: BaseRule) -> None:
        self._rules.append(rule)
        self._rules.sort(key=lambda r: (-r.priority, r.rule_id))

    def list_rules(self) -> list[BaseRule]:
        return list(self._rules)

    def compute_rule_pack_hash(self) -> str:
        signature = "|".join(f"{r.rule_id}:{r.phase}:{r.priority}" for r in self._rules)
        digest = hashlib.sha256(signature.encode("utf-8")).hexdigest()[:16]
        return f"sha256:{digest}"


def build_default_registry() -> RuleRegistry:
    """Build default Sprint 09 registry (algebra..transforms + physics core)."""
    rules: list[BaseRule] = [
        *build_algebra_rules(),
        *build_matrix_rules(),
        *build_limit_rules(),
        *build_derivative_rules(),
        *build_integral_rules(),
        *build_ode_rules(),
        *build_series_rules(),
        *build_multivar_rules(),
        *build_special_rules(),
        *build_transform_rules(),
        *build_physics_rules(),
    ]
    return RuleRegistry(rules=rules)


__all__ = [
    "ConstEvalRule",
    "RuleRegistry",
    "SimplifyFractionRule",
    "build_default_registry",
]
