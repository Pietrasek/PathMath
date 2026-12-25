"""SolutionDocument v1.0.0 and HealthResponse Pydantic contracts."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from shared_schemas.conventions import AssumptionItem, ConventionProfile, DetailLevel
from shared_schemas.errors import DimensionalErrorDetail, DimensionVector
from shared_schemas.plots import PlotSpec

SolutionStatus = Literal[
    "solved",
    "solved_with_fallback",
    "dimensional_error",
    "domain_error",
    "parse_error",
    "verification_failed",
    "timeout",
    "unsupported",
]

VerificationStatus = Literal["passed", "failed", "skipped"]
WorkerPoolName = Literal["cache", "fast", "heavy", "inline_guard"]


class ProblemSpec(BaseModel):
    """Normalized problem metadata echoed in SolutionDocument."""

    model_config = ConfigDict(extra="forbid")

    raw_latex: str
    canonical_latex: str
    module: str
    operation: str
    assumptions: list[AssumptionItem] = Field(default_factory=list)
    conventions: ConventionProfile = Field(default_factory=ConventionProfile)
    detail_level: DetailLevel = "standard"


class ResultSpec(BaseModel):
    """Final symbolic, numeric, and dimensional result."""

    model_config = ConfigDict(extra="forbid")

    latex: str
    simplified_latex: str
    numeric_approx: str | None = None
    unit: str | None = None
    dimension_vector: DimensionVector | None = None
    domain_conditions: list[str] = Field(default_factory=list)


class VerificationResult(BaseModel):
    """Verification status attached to an individual derivation step."""

    model_config = ConfigDict(extra="forbid")

    method: str = Field(min_length=1)
    status: VerificationStatus
    numeric_max_error: float | None = None
    dimensional_ok: bool | None = None


class StepNode(BaseModel):
    """Single line-by-line derivation step with collapsible substeps (Decision 2A)."""

    model_config = ConfigDict(extra="forbid")

    step_id: str = Field(min_length=1)
    index: int = Field(ge=1)
    level: int = Field(ge=0, le=4)
    rule_id: str = Field(min_length=1)
    rule_category: str = Field(min_length=1)
    granularity_min: DetailLevel
    explanation_key: str = Field(min_length=1)
    explanation_params: dict[str, Any] = Field(default_factory=dict)
    before_latex: str
    after_latex: str
    equation_line_latex: str
    substeps: list[StepNode] = Field(default_factory=list)
    domain_conditions_added: list[str] = Field(default_factory=list)
    verification: VerificationResult


StepNode.model_rebuild()


class VerificationSummary(BaseModel):
    """Aggregate mathematical and dimensional verification signature."""

    model_config = ConfigDict(extra="forbid")

    all_steps_verified: bool
    methods_used: list[str] = Field(default_factory=list)
    final_check_status: VerificationStatus
    max_numeric_error: float | None = None


class DiagnosticsInfo(BaseModel):
    """Execution telemetry, cache hit flag, fallback warning (3A), and error detail."""

    model_config = ConfigDict(extra="forbid")

    execution_ms: int = Field(ge=0)
    worker_pool: WorkerPoolName
    cache_hit: bool
    step_count: int = Field(ge=0)
    fallback_used: bool
    fallback_warning_key: str | None = None
    error: DimensionalErrorDetail | None = None


class SolutionDocument(BaseModel):
    """Canonical language-independent step-by-step response contract v1.0.0."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0.0"] = "1.0.0"
    engine_version: str = Field(min_length=1)
    rule_pack_hash: str = Field(pattern=r"^sha256:[a-f0-9]+$")
    request_fingerprint: str = Field(pattern=r"^sha256:[a-f0-9]+$")
    status: SolutionStatus
    problem: ProblemSpec
    result: ResultSpec | None = None
    steps: list[StepNode] = Field(default_factory=list)
    verification_summary: VerificationSummary
    plots: list[PlotSpec] = Field(default_factory=list)
    diagnostics: DiagnosticsInfo


class HealthResponse(BaseModel):
    """Health check payload for GET /api/v1/health."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "degraded"]
    service: str = "mathdf-plus-api"
    engine_version: str
    rule_pack_hash: str = Field(pattern=r"^sha256:[a-f0-9]+$")
    redis: Literal["ok", "unavailable"]
    workers: dict[str, Literal["standby", "ready", "unavailable"]] = Field(default_factory=dict)
