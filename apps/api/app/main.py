"""FastAPI application factory with v2 middleware hooks, Redis/ARQ lifespan, and v1 routes."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app.api.v1 import conventions, health, jobs, solve
from app.config import get_settings
from app.middleware.feature_gate import AllowAllFeatureGate
from app.middleware.identity import AnonymousIdentityProvider
from app.middleware.rate_limit import AntiDoSRedisRateLimiter
from math_engine import __version__ as ENGINE_VERSION


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    redis_client = Redis.from_url(settings.redis_url, socket_connect_timeout=1.5)
    arq_pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))

    app.state.redis_client = redis_client
    app.state.arq_pool = arq_pool
    app.state.identity_provider = AnonymousIdentityProvider()
    app.state.rate_limiter = AntiDoSRedisRateLimiter(
        redis_client, max_requests_per_minute=settings.rate_limit_rpm
    )
    app.state.feature_gate = AllowAllFeatureGate()

    try:
        yield
    finally:
        await arq_pool.aclose()
        await redis_client.aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]

    app = FastAPI(
        title="MathDF++ API",
        version=ENGINE_VERSION,
        description="Stateless symbolic and physics step-by-step calculator API (v1).",
        lifespan=_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["http://localhost:3000"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    app.include_router(health.router, prefix="/api/v1")
    app.include_router(conventions.router, prefix="/api/v1")
    app.include_router(solve.router, prefix="/api/v1")
    app.include_router(jobs.router, prefix="/api/v1")
    return app


app = create_app()
