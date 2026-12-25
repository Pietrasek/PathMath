"""Verifier protocol and outcome dataclass."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from math_engine.ast.nodes import ExprNode
from math_engine.context.assumptions import AssumptionContext
from shared_schemas import ConventionProfile, VerificationResult


@dataclass(frozen=True, slots=True)
class StepVerificationOutcome:
    result: VerificationResult
    detail: str = ""


class Verifier(Protocol):
    def verify_step(
        self,
        before: ExprNode,
        after: ExprNode,
        assumptions: AssumptionContext,
        conventions: ConventionProfile,
    ) -> VerificationResult: ...
