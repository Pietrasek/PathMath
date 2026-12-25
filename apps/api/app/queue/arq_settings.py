"""ARQ WorkerSettings for fast and heavy isolated CAS queues (Decision 5A)."""

from __future__ import annotations

from typing import Any

from arq.connections import RedisSettings
from redis.asyncio import Redis

from app.config import get_settings
from app.queue.tasks import solve_task


async def _on_startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    ctx["redis_client"] = Redis.from_url(settings.redis_url)


async def _on_shutdown(ctx: dict[str, Any]) -> None:
    client: Redis | None = ctx.get("redis_client")
    if client is not None:
        await client.aclose()


def _redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(get_settings().redis_url)


class FastWorkerSettings:
    functions = [solve_task]
    queue_name = "arq:queue:fast"
    health_check_key = "arq:health:fast"
    health_check_interval = 10
    job_timeout = 15
    max_jobs = 1
    on_startup = _on_startup
    on_shutdown = _on_shutdown
    redis_settings = _redis_settings()


class HeavyWorkerSettings:
    functions = [solve_task]
    queue_name = "arq:queue:heavy"
    health_check_key = "arq:health:heavy"
    health_check_interval = 10
    job_timeout = 40
    max_jobs = 1
    on_startup = _on_startup
    on_shutdown = _on_shutdown
    redis_settings = _redis_settings()
