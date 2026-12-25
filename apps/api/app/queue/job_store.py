"""Redis-backed job state store, cancellation flag, and event log for SSE."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from redis.asyncio import Redis

from shared_schemas import JobState, JobStatusResponse, SolutionDocument

logger = logging.getLogger(__name__)

_JOB_TTL_SEC = 3600
_TERMINAL_STATES: frozenset[str] = frozenset({"completed", "failed", "cancelled"})


def is_terminal_state(status: str) -> bool:
    return status in _TERMINAL_STATES


def _state_key(job_id: str) -> str:
    return f"job:state:{job_id}"


def _eventlog_key(job_id: str) -> str:
    return f"job:eventlog:{job_id}"


def _channel_key(job_id: str) -> str:
    return f"job:events:{job_id}"


def _cancel_key(job_id: str) -> str:
    return f"job:cancel:{job_id}"


class JobStore:
    """Async Redis store tracking job lifecycle and SSE event stream history."""

    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def set_state(
        self,
        job_id: str,
        status: JobState,
        *,
        result: SolutionDocument | None = None,
        error: str | None = None,
    ) -> None:
        payload = JobStatusResponse(
            job_id=job_id,
            status=status,
            result=result,
            error=error,
        )
        await self._redis.set(_state_key(job_id), payload.model_dump_json(), ex=_JOB_TTL_SEC)

    async def get_state(self, job_id: str) -> JobStatusResponse | None:
        raw = await self._redis.get(_state_key(job_id))
        if raw is None:
            return None
        text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        return JobStatusResponse.model_validate_json(text)

    async def publish_event(
        self,
        job_id: str,
        event_type: str,
        data: dict[str, Any],
    ) -> None:
        envelope = {
            "event": event_type,
            "data": {
                "job_id": job_id,
                "timestamp": datetime.now(UTC).isoformat(),
                **data,
            },
        }
        serialized = json.dumps(envelope, ensure_ascii=False)
        pipe = self._redis.pipeline()
        pipe.rpush(_eventlog_key(job_id), serialized)
        pipe.expire(_eventlog_key(job_id), _JOB_TTL_SEC)
        pipe.publish(_channel_key(job_id), serialized)
        await pipe.execute()

    async def get_event_log(self, job_id: str) -> list[dict[str, Any]]:
        raw_result: Any = self._redis.lrange(_eventlog_key(job_id), 0, -1)
        raw_items = await raw_result
        events: list[dict[str, Any]] = []
        for item in raw_items:
            text = item.decode("utf-8") if isinstance(item, bytes) else str(item)
            try:
                events.append(json.loads(text))
            except json.JSONDecodeError:
                continue
        return events

    def channel_name(self, job_id: str) -> str:
        return _channel_key(job_id)

    async def request_cancel(self, job_id: str) -> None:
        await self._redis.set(_cancel_key(job_id), "1", ex=_JOB_TTL_SEC)

    async def is_cancelled(self, job_id: str) -> bool:
        val = await self._redis.get(_cancel_key(job_id))
        return val is not None
