"""FeatureGate port (v1 allows all features without paywalls)."""

from __future__ import annotations

from typing import Protocol

from app.middleware.identity import IdentityContext


class FeatureGate(Protocol):
    async def is_enabled(self, feature: str, identity: IdentityContext) -> bool: ...


class AllowAllFeatureGate:
    """Default v1 feature gate opening 100% of modules."""

    async def is_enabled(self, feature: str, identity: IdentityContext) -> bool:
        return True
