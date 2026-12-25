"""Convention profile resolution and catalog metadata (Decision 1A)."""

from __future__ import annotations

from math_engine.context.physical_presets import PHYSICAL_PRESETS
from shared_schemas import (
    ConventionProfile,
    ConventionsCatalogResponse,
    FourierConvention,
    LogBase,
    SphericalConvention,
)


def resolve_conventions(
    profile: ConventionProfile,
    module: str,
    *,
    explicit_imaginary_unit: bool = False,
) -> ConventionProfile:
    """Resolve effective conventions for a request (RLC defaults to imaginary unit j)."""
    if module in {"physics_rlc", "rlc"} and not explicit_imaginary_unit:
        return profile.model_copy(update={"imaginary_unit": "j"})
    return profile


def get_conventions_catalog(
    *,
    default_log_base: LogBase = "ln",
    default_fourier: FourierConvention = "physics_angular",
    default_spherical: SphericalConvention = "iso_physics",
) -> ConventionsCatalogResponse:
    """Return supported notation conventions and default physical presets."""
    defaults = ConventionProfile(
        fourier=default_fourier,
        spherical=default_spherical,
        imaginary_unit="i",
        log_base=default_log_base,
        unit_system="SI",
        z_transform="unilateral",
    )
    return ConventionsCatalogResponse(
        defaults=defaults,
        supported={
            "fourier": ["physics_angular", "math_unitary", "engineering_freq"],
            "spherical": ["iso_physics", "math_us"],
            "imaginary_unit": ["i", "j"],
            "log_base": ["ln", "log10"],
            "unit_system": ["SI"],
            "z_transform": ["unilateral", "bilateral"],
        },
        physical_presets=PHYSICAL_PRESETS,
    )
