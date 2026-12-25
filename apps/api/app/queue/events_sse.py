"""Server-Sent Events (SSE) async generator backed by Redis event log and Pub/Sub."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from redis.asyncio import Redis

from app.queue.job_store import JobStore, is_terminal_state


def format_sse_frame(event_type: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event_type}\ndata: {payload}\n\n"


async def stream_job_events(
    redis_client: Redis,
    job_id: str,
    *,
    max_wait_sec: float = 45.0,
) -> AsyncIterator[str]:
    """Replay past job events then stream live updates until a terminal event occurs."""
    job_store = JobStore(redis_client)
    seen_count = 0

    existing = await job_store.get_event_log(job_id)
    for item in existing:
        seen_count += 1
        ev_type = str(item.get("event", "progress"))
        ev_data = item.get("data", {})
        yield format_sse_frame(ev_type, ev_data)
        if is_terminal_state(ev_type):
            return

    state = await job_store.get_state(job_id)
    if state is not None and is_terminal_state(state.status):
        yield format_sse_frame(state.status, {"job_id": job_id, "status": state.status})
        return

    pubsub = redis_client.pubsub()
    await pubsub.subscribe(job_store.channel_name(job_id))
    loop = asyncio.get_running_loop()
    deadline = loop.time() + max_wait_sec

    try:
        while loop.time() < deadline:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message is None:
                # Re-check state periodically in case an event arrived between replay and subscribe.
                current = await job_store.get_state(job_id)
                if current is not None and is_terminal_state(current.status):
                    yield format_sse_frame(
                        current.status, {"job_id": job_id, "status": current.status}
                    )
                    return
                yield ": keepalive\n\n"
                continue

            raw_data = message.get("data")
            text = raw_data.decode("utf-8") if isinstance(raw_data, bytes) else str(raw_data)
            try:
                envelope = json.loads(text)
            except json.JSONDecodeError:
                continue
            ev_type = str(envelope.get("event", "progress"))
            ev_data = envelope.get("data", {})
            if seen_count > 0 and ev_type == "queued":
                continue
            yield format_sse_frame(ev_type, ev_data)
            if is_terminal_state(ev_type):
                return
    finally:
        await pubsub.unsubscribe(job_store.channel_name(job_id))
        await pubsub.aclose()  # type: ignore[no-untyped-call]
