"""GET /api/v1/conventions endpoint returning active defaults and physical presets."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import get_settings
from math_engine.context.conventions import get_conventions_catalog
from shared_schemas import ConventionsCatalogResponse

router = APIRouter(tags=["conventions"])


@router.get("/conventions", response_model=ConventionsCatalogResponse)
async def list_conventions() -> ConventionsCatalogResponse:
    settings = get_settings()
    return get_conventions_catalog(
        default_log_base=settings.default_log_base,
        default_fourier=settings.default_fourier_convention,
        default_spherical=settings.default_spherical_convention,
    )
