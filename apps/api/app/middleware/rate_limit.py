"""RateLimitPolicy port (v1 protects CPU via Redis anti-DoS per-IP counter)."""

from __future__ import annotations

import logging
import time
from typing import Protocol

from redis.asyncio import Redis

logger = logging.getLogger(__name__)


class RateLimitPolicy(Protocol):
    async def check_allowed(self, client_key: str) -> bool: ...


class AntiDoSRedisRateLimiter:
    """Fixed-window 60-second anti-DoS rate limiter backed by Redis."""

    def __init__(self, redis_client: Redis | None, *, max_requests_per_minute: int = 120) -> None:
        self._redis = redis_client
        self._max_rpm = max_requests_per_minute

    async def check_allowed(self, client_key: str) -> bool:
        if self._redis is None or self._max_rpm <= 0:
            return True
        bucket = int(time.time() // 60)
        key = f"rl:v1:{client_key}:{bucket}"
        try:
            count = int(await self._redis.incr(key))
            if count == 1:
                await self._redis.expire(key, 65)
            return count <= self._max_rpm
        except Exception:
            logger.warning("Rate limiter Redis check failed; allowing request in v1 fallback.")
            return True
