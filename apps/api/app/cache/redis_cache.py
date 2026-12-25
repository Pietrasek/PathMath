"""Language-independent canonical Redis cache with single-flight locking."""

from __future__ import annotations

import hashlib
import json
import logging

from redis.asyncio import Redis

from shared_schemas import AssumptionItem, ConventionProfile, DetailLevel, SolutionDocument

logger = logging.getLogger(__name__)


def build_cache_key(
    *,
    engine_version: str,
    rule_pack_hash: str,
    module: str,
    operation: str,
    canonical_ast_hash: str,
    assumptions: list[AssumptionItem],
    conventions: ConventionProfile,
    detail_level: DetailLevel,
) -> str:
    """Compute canonical Redis cache key excluding client_locale so PL/EN share 100%."""
    sorted_assumptions = sorted(
        (a.model_dump() for a in assumptions),
        key=lambda item: (item["symbol"], item["predicate"], item["value"], item["source"]),
    )
    payload = "|".join(
        [
            engine_version,
            rule_pack_hash,
            module,
            operation,
            canonical_ast_hash,
            json.dumps(sorted_assumptions, sort_keys=True, separators=(",", ":")),
            json.dumps(conventions.model_dump(), sort_keys=True, separators=(",", ":")),
            detail_level,
        ]
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"sol:v1:{digest}"


class RedisSolutionCache:
    """Async Redis cache storing canonical language-independent SolutionDocuments."""

    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def get(self, cache_key: str) -> SolutionDocument | None:
        try:
            raw = await self._redis.get(cache_key)
            if raw is None:
                return None
            text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
            doc = SolutionDocument.model_validate_json(text)
            updated_diag = doc.diagnostics.model_copy(
                update={"cache_hit": True, "worker_pool": "cache"}
            )
            return doc.model_copy(update={"diagnostics": updated_diag})
        except Exception:
            logger.warning("Redis cache get failed for key %s", cache_key)
            return None

    async def set(self, cache_key: str, document: SolutionDocument, *, ttl_sec: int) -> None:
        try:
            await self._redis.set(cache_key, document.model_dump_json(), ex=ttl_sec)
        except Exception:
            logger.warning("Redis cache set failed for key %s", cache_key)

    async def acquire_single_flight(self, cache_key: str, *, ttl_sec: int = 35) -> bool:
        try:
            lock_key = f"cache_lock:{cache_key}"
            acquired = await self._redis.set(lock_key, "1", nx=True, ex=ttl_sec)
            return bool(acquired)
        except Exception:
            return True

    async def release_single_flight(self, cache_key: str) -> None:
        try:
            await self._redis.delete(f"cache_lock:{cache_key}")
        except Exception:
            return
