"""API request and async job acceptance models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from shared_schemas.conventions import AssumptionItem, ConventionProfile, DetailLevel
from shared_schemas.solution import SolutionDocument

ClientLocale = Literal["pl", "en"]
JobState = Literal["queued", "running", "completed", "failed", "cancelled"]


class SolveRequest(BaseModel):
    """Request payload for POST /api/v1/solve."""

    model_config = ConfigDict(extra="forbid")

    latex_input: str = Field(min_length=1, max_length=4000)
    module: str = Field(default="auto", min_length=1, max_length=64)
    operation: str | None = Field(default=None, max_length=128)
    assumptions: list[AssumptionItem] = Field(default_factory=list, max_length=32)
    conventions: ConventionProfile = Field(default_factory=ConventionProfile)
    detail_level: DetailLevel = "standard"
    # Used strictly for telemetry/UX; MUST NOT be part of Redis cache keys.
    client_locale: ClientLocale = "pl"


class JobAcceptedResponse(BaseModel):
    """Response payload for HTTP 202 Accepted async solve jobs."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(min_length=1, max_length=128)
    status: Literal["queued", "running"] = "queued"
    status_url: str = Field(min_length=1)
    events_url: str = Field(min_length=1)


class JobStatusResponse(BaseModel):
    """Response payload for GET /api/v1/jobs/{job_id}."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(min_length=1, max_length=128)
    status: JobState
    result: SolutionDocument | None = None
    error: str | None = None
