"""Assumption context, conventions resolution, and physical presets."""

from math_engine.context.assumptions import AssumptionContext
from math_engine.context.conventions import get_conventions_catalog, resolve_conventions
from math_engine.context.physical_presets import PHYSICAL_PRESETS

__all__ = [
    "PHYSICAL_PRESETS",
    "AssumptionContext",
    "get_conventions_catalog",
    "resolve_conventions",
]
