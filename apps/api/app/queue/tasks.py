"""ARQ background task executing MathDF++ requests inside the OS sandbox."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import threading
from typing import Any, Literal

from redis.asyncio import Redis

from app.cache.redis_cache import RedisSolutionCache
from app.config import get_settings
from app.queue.job_store import JobStore
from app.sandbox.runner import run_in_sandbox
from math_engine import RULE_PACK_HASH
from math_engine import __version__ as ENGINE_VERSION
from math_engine.serializer.solution_serializer import build_solution_document
from shared_schemas import (
    AssumptionItem,
    ConventionProfile,
    DimensionalErrorDetail,
    SolutionDocument,
    SolveRequest,
)

logger = logging.getLogger(__name__)


def _build_sandbox_error_doc(
    req: SolveRequest,
    *,
    pool_name: Literal["fast", "heavy"],
    status: Literal["timeout", "verification_failed", "unsupported"],
    code: str,
    message_key: str,
    message_params: dict[str, Any],
    elapsed_ms: int,
) -> SolutionDocument:
    fp = f"sha256:{hashlib.sha256(req.latex_input.encode('utf-8')).hexdigest()[:16]}"
    return build_solution_document(
        engine_version=ENGINE_VERSION,
        rule_pack_hash=RULE_PACK_HASH,
        request_fingerprint=fp,
        status=status,
        raw_latex=req.latex_input,
        canonical_latex=req.latex_input,
        module=req.module if req.module != "auto" else "unknown",
        operation=req.operation or "evaluate",
        assumptions=[AssumptionItem.model_validate(a.model_dump()) for a in req.assumptions],
        conventions=ConventionProfile.model_validate(req.conventions.model_dump()),
        detail_level=req.detail_level,
        result_latex=None,
        steps=[],
        methods_used=[],
        final_check_status="failed",
        all_steps_verified=False,
        max_numeric_error=None,
        execution_ms=elapsed_ms,
        worker_pool=pool_name,
        fallback_used=False,
        error=DimensionalErrorDetail(
            code=code,
            message_key=message_key,
            message_params=message_params,
        ),
    )


async def _poll_cancel_flag(
    job_store: JobStore,
    job_id: str,
    cancel_event: threading.Event,
    stop_event: asyncio.Event,
) -> None:
    while not stop_event.is_set():
        try:
            if await job_store.is_cancelled(job_id):
                cancel_event.set()
                return
        except Exception:
            pass
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=0.1)
        except TimeoutError:
            continue


async def solve_task(
    ctx: dict[str, Any],
    job_id: str,
    request_dict: dict[str, Any],
    cache_key: str,
    pool_name: Literal["fast", "heavy"] = "fast",
) -> str:
    """Execute solve request in an isolated OS sandbox and update Redis cache & SSE."""
    settings = get_settings()
    redis_client: Redis = ctx["redis_client"]
    job_store = JobStore(redis_client)
    cache = RedisSolutionCache(redis_client)
    req = SolveRequest.model_validate(request_dict)

    if await job_store.is_cancelled(job_id):
        await job_store.set_state(job_id, "cancelled", error="Cancelled before start")
        await job_store.publish_event(job_id, "cancelled", {"status": "cancelled"})
        await cache.release_single_flight(cache_key)
        return "cancelled"

    await job_store.set_state(job_id, "running")
    await job_store.publish_event(job_id, "running", {"status": "running", "pool": pool_name})

    timeout_sec = (
        float(settings.fast_timeout_sec)
        if pool_name == "fast"
        else float(settings.heavy_timeout_sec)
    )
    mem_limit_mb = (
        settings.fast_mem_limit_mb if pool_name == "fast" else settings.heavy_mem_limit_mb
    )
    cpu_limit_sec = max(1, int(timeout_sec) - 1)

    payload_json = json.dumps(
        {
            **req.model_dump(),
            "worker_pool": pool_name,
            "telemetry_log_path": settings.telemetry_log_path,
            "security_limits": {
                "max_latex_length": settings.max_latex_length,
                "max_ast_depth": settings.max_ast_depth,
                "max_unique_symbols": settings.max_unique_symbols,
                "max_matrix_size": settings.max_matrix_size,
            },
        }
    )

    cancel_event = threading.Event()
    stop_poll = asyncio.Event()
    poller = asyncio.create_task(_poll_cancel_flag(job_store, job_id, cancel_event, stop_poll))
    try:
        sandbox_res = await asyncio.to_thread(
            run_in_sandbox,
            "app.sandbox.runner.sandbox_solve_entrypoint",
            payload_json,
            timeout_sec=timeout_sec,
            mem_limit_mb=mem_limit_mb,
            cpu_limit_sec=cpu_limit_sec,
            cancel_check=cancel_event.is_set,
        )
    finally:
        stop_poll.set()
        await poller
        await cache.release_single_flight(cache_key)

    if sandbox_res.status == "cancelled":
        await job_store.set_state(job_id, "cancelled", error=sandbox_res.error)
        await job_store.publish_event(job_id, "cancelled", {"status": "cancelled"})
        return "cancelled"

    if sandbox_res.status == "timeout":
        doc = _build_sandbox_error_doc(
            req,
            pool_name=pool_name,
            status="timeout",
            code="COMPUTE_TIMEOUT",
            message_key="errors.compute.timeout",
            message_params={"timeout_sec": int(timeout_sec)},
            elapsed_ms=sandbox_res.elapsed_ms,
        )
        await job_store.set_state(job_id, "completed", result=doc)
        await job_store.publish_event(
            job_id,
            "completed",
            {"status": "completed", "result_status": doc.status},
        )
        return "completed"

    if sandbox_res.status != "ok" or sandbox_res.payload_json is None:
        logger.error("Sandbox failure for job %s: %s", job_id, sandbox_res.error)
        await job_store.set_state(job_id, "failed", error=sandbox_res.error or "Sandbox error")
        await job_store.publish_event(
            job_id,
            "failed",
            {"status": "failed", "error": sandbox_res.error or "Sandbox error"},
        )
        return "failed"

    doc = SolutionDocument.model_validate_json(sandbox_res.payload_json)
    ttl = (
        settings.cache_ttl_solved_sec
        if doc.status in ("solved", "solved_with_fallback")
        else settings.cache_ttl_error_sec
    )
    await cache.set(cache_key, doc, ttl_sec=ttl)
    await job_store.set_state(job_id, "completed", result=doc)
    await job_store.publish_event(
        job_id,
        "completed",
        {
            "status": "completed",
            "result_status": doc.status,
            "step_count": doc.diagnostics.step_count,
        },
    )
    return "completed"
