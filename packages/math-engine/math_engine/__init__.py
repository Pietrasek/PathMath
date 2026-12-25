"""MathDF++ deterministic step-by-step CAS engine (Sprint 01 skeleton)."""

from __future__ import annotations

from pathlib import Path

from math_engine.parser.security_guard import SecurityLimits
from math_engine.rules.engine import ENGINE_VERSION, StepEngine
from math_engine.rules.registry import build_default_registry
from shared_schemas import AssumptionItem, ConventionProfile, DetailLevel, SolutionDocument

__version__ = ENGINE_VERSION
RULE_PACK_HASH = build_default_registry().compute_rule_pack_hash()

_DEFAULT_ENGINE = StepEngine()


def solve_expression(
    raw_latex: str,
    *,
    module: str = "auto",
    operation: str | None = None,
    assumptions: list[AssumptionItem] | None = None,
    conventions: ConventionProfile | None = None,
    detail_level: DetailLevel = "standard",
    worker_pool: str = "inline_guard",
    telemetry_path: Path | None = None,
    security_limits: SecurityLimits | None = None,
) -> SolutionDocument:
    """High-level entry point executing the deterministic StepEngine pipeline."""
    engine = (
        StepEngine(telemetry_path=telemetry_path, security_limits=security_limits)
        if telemetry_path is not None or security_limits is not None
        else _DEFAULT_ENGINE
    )
    return engine.solve(
        raw_latex,
        module=module,
        operation=operation,
        assumptions=assumptions,
        conventions=conventions,
        detail_level=detail_level,
        worker_pool=worker_pool,
    )


__all__ = ["RULE_PACK_HASH", "StepEngine", "__version__", "solve_expression"]
