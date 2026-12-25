"""FastAPI application factory (Sprint 00 health endpoint only)."""

from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import FastAPI, Response, status
from redis.asyncio import Redis

from app.config import get_settings
from math_engine import RULE_PACK_HASH
from math_engine import __version__ as ENGINE_VERSION
from shared_schemas import HealthResponse


async def _check_redis(redis_url: str) -> Literal["ok", "unavailable"]:
    client = Redis.from_url(redis_url, socket_connect_timeout=1.0, socket_timeout=1.0)
    try:
        pong = await asyncio.wait_for(client.ping(), timeout=1.5)
        return "ok" if pong else "unavailable"
    except Exception:
        return "unavailable"
    finally:
        await client.aclose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="MathDF++ API",
        version=ENGINE_VERSION,
        description="Stateless symbolic and physics step-by-step calculator API (v1).",
    )

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    async def health(response: Response) -> HealthResponse:
        settings = get_settings()
        redis_status = await _check_redis(settings.redis_url)
        overall: Literal["ok", "degraded"] = "ok" if redis_status == "ok" else "degraded"
        if redis_status != "ok":
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(
            status=overall,
            engine_version=ENGINE_VERSION,
            rule_pack_hash=RULE_PACK_HASH,
            redis=redis_status,
            workers={"fast": "standby", "heavy": "standby"},
        )

    return app


app = create_app()
