"""Canonical builder for SolutionDocument v1.0.0 payloads."""

from __future__ import annotations

from shared_schemas import (
    AssumptionItem,
    ConventionProfile,
    DetailLevel,
    DiagnosticsInfo,
    DimensionalErrorDetail,
    DimensionVector,
    PlotSpec,
    ProblemSpec,
    ResultSpec,
    SolutionDocument,
    SolutionStatus,
    StepNode,
    VerificationStatus,
    VerificationSummary,
    WorkerPoolName,
)


def build_solution_document(
    *,
    engine_version: str,
    rule_pack_hash: str,
    request_fingerprint: str,
    status: SolutionStatus,
    raw_latex: str,
    canonical_latex: str,
    module: str,
    operation: str,
    assumptions: list[AssumptionItem],
    conventions: ConventionProfile,
    detail_level: DetailLevel,
    result_latex: str | None,
    steps: list[StepNode],
    methods_used: list[str],
    final_check_status: VerificationStatus,
    all_steps_verified: bool,
    max_numeric_error: float | None,
    execution_ms: int,
    worker_pool: WorkerPoolName,
    fallback_used: bool,
    fallback_warning_key: str | None = None,
    cache_hit: bool = False,
    error: DimensionalErrorDetail | None = None,
    domain_conditions: list[str] | None = None,
    plots: list[PlotSpec] | None = None,
    simplified_latex: str | None = None,
    numeric_approx: str | None = None,
    unit: str | None = None,
    dimension_vector: DimensionVector | None = None,
) -> SolutionDocument:
    """Construct a fully validated, language-independent SolutionDocument v1.0.0."""
    result_spec = (
        ResultSpec(
            latex=result_latex,
            simplified_latex=simplified_latex if simplified_latex is not None else result_latex,
            numeric_approx=numeric_approx,
            unit=unit,
            dimension_vector=dimension_vector,
            domain_conditions=domain_conditions or [],
        )
        if result_latex is not None
        else None
    )
    return SolutionDocument(
        schema_version="1.0.0",
        engine_version=engine_version,
        rule_pack_hash=rule_pack_hash,
        request_fingerprint=request_fingerprint,
        status=status,
        problem=ProblemSpec(
            raw_latex=raw_latex,
            canonical_latex=canonical_latex,
            module=module,
            operation=operation,
            assumptions=assumptions,
            conventions=conventions,
            detail_level=detail_level,
        ),
        result=result_spec,
        steps=steps,
        verification_summary=VerificationSummary(
            all_steps_verified=all_steps_verified,
            methods_used=methods_used,
            final_check_status=final_check_status,
            max_numeric_error=max_numeric_error,
        ),
        plots=plots or [],
        diagnostics=DiagnosticsInfo(
            execution_ms=max(0, execution_ms),
            worker_pool=worker_pool,
            cache_hit=cache_hit,
            step_count=len(steps),
            fallback_used=fallback_used,
            fallback_warning_key=fallback_warning_key,
            error=error,
        ),
    )
