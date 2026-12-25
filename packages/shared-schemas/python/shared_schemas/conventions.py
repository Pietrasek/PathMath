"""Convention profiles and assumption models (Decision 1A defaults)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FourierConvention = Literal["physics_angular", "math_unitary", "engineering_freq"]
SphericalConvention = Literal["iso_physics", "math_us"]
ImaginaryUnit = Literal["i", "j"]
LogBase = Literal["ln", "log10"]
ZTransformConvention = Literal["unilateral", "bilateral"]
DetailLevel = Literal["standard", "detailed"]
AssumptionPredicate = Literal["in", "gt", "ge", "lt", "le", "ne", "eq"]
AssumptionSource = Literal["user", "default", "physical_preset"]


class AssumptionItem(BaseModel):
    """Single mathematical or physical assumption attached to a symbol."""

    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=16)
    predicate: AssumptionPredicate
    value: str = Field(min_length=1, max_length=32)
    source: AssumptionSource = "user"


class ConventionProfile(BaseModel):
    """Explicit notation and transform conventions (Decision 1A defaults)."""

    model_config = ConfigDict(extra="forbid")

    fourier: FourierConvention = "physics_angular"
    spherical: SphericalConvention = "iso_physics"
    imaginary_unit: ImaginaryUnit = "i"
    log_base: LogBase = "ln"
    unit_system: Literal["SI"] = "SI"
    z_transform: ZTransformConvention = "unilateral"


class ConventionsCatalogResponse(BaseModel):
    """Metadata catalog returned by GET /api/v1/conventions."""

    model_config = ConfigDict(extra="forbid")

    defaults: ConventionProfile
    supported: dict[str, list[str]]
    physical_presets: dict[str, list[AssumptionItem]]
