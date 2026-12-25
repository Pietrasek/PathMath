"""IdentityProvider port (v1 uses AnonymousIdentityProvider; v2 swaps in JWT/OAuth)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from fastapi import Request


@dataclass(frozen=True, slots=True)
class IdentityContext:
    user_id: str | None
    tier: str
    is_authenticated: bool


class IdentityProvider(Protocol):
    async def resolve(self, request: Request) -> IdentityContext: ...


class AnonymousIdentityProvider:
    """Default v1 stateless guest identity provider."""

    async def resolve(self, request: Request) -> IdentityContext:
        return IdentityContext(user_id=None, tier="anonymous_v1", is_authenticated=False)
