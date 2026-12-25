"""GET /api/v1/health endpoint checking Redis and ARQ worker heartbeats."""

from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from redis.asyncio import Redis

from math_engine import RULE_PACK_HASH
from math_engine import __version__ as ENGINE_VERSION
from shared_schemas import HealthResponse

router = APIRouter(tags=["system"])


async def _check_redis(redis_client: Redis) -> Literal["ok", "unavailable"]:
    try:
        pong = await asyncio.wait_for(redis_client.ping(), timeout=1.5)
        return "ok" if pong else "unavailable"
    except Exception:
        return "unavailable"


async def _check_worker(
    redis_client: Redis,
    health_key: str,
) -> Literal["ready", "standby", "unavailable"]:
    try:
        raw = await asyncio.wait_for(redis_client.get(health_key), timeout=1.0)
        return "ready" if raw else "standby"
    except Exception:
        return "unavailable"


@router.get("/health", response_model=HealthResponse)
async def health(request: Request, response: Response) -> HealthResponse:
    redis_client: Redis = request.app.state.redis_client
    redis_status = await _check_redis(redis_client)
    fast_status = (
        await _check_worker(redis_client, "arq:health:fast")
        if redis_status == "ok"
        else "unavailable"
    )
    heavy_status = (
        await _check_worker(redis_client, "arq:health:heavy")
        if redis_status == "ok"
        else "unavailable"
    )
    overall: Literal["ok", "degraded"] = "ok" if redis_status == "ok" else "degraded"
    if redis_status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status=overall,
        engine_version=ENGINE_VERSION,
        rule_pack_hash=RULE_PACK_HASH,
        redis=redis_status,
        workers={"fast": fast_status, "heavy": heavy_status},
    )
