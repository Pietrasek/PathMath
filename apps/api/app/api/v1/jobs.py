"""Job status, SSE event stream, and cancellation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from redis.asyncio import Redis

from app.queue.events_sse import stream_job_events
from app.queue.job_store import JobStore
from shared_schemas import JobStatusResponse

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str, request: Request) -> JobStatusResponse:
    redis_client: Redis = request.app.state.redis_client
    job_store = JobStore(redis_client)
    state = await job_store.get_state(job_id)
    if state is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return state


@router.get("/{job_id}/events")
async def get_job_events(job_id: str, request: Request) -> StreamingResponse:
    redis_client: Redis = request.app.state.redis_client
    job_store = JobStore(redis_client)
    state = await job_store.get_state(job_id)
    if state is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    return StreamingResponse(
        stream_job_events(redis_client, job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/{job_id}", status_code=status.HTTP_202_ACCEPTED)
async def cancel_job(job_id: str, request: Request) -> dict[str, str]:
    redis_client: Redis = request.app.state.redis_client
    job_store = JobStore(redis_client)
    state = await job_store.get_state(job_id)
    if state is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    await job_store.request_cancel(job_id)
    await job_store.set_state(job_id, "cancelled", error="Cancelled by client")
    await job_store.publish_event(job_id, "cancelled", {"status": "cancelled"})
    return {"job_id": job_id, "status": "cancelled"}
