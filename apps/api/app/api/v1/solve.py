"""POST /api/v1/solve endpoint with cache fast-path and ARQ async fallback."""

from __future__ import annotations

import asyncio
import hashlib
import time
import uuid
from typing import Literal

from arq import ArqRedis
from fastapi import APIRouter, HTTPException, Request, Response, status
from redis.asyncio import Redis

from app.cache.redis_cache import RedisSolutionCache, build_cache_key
from app.config import get_settings
from app.middleware.feature_gate import FeatureGate
from app.middleware.identity import IdentityProvider
from app.middleware.rate_limit import RateLimitPolicy
from app.queue.job_store import JobStore
from math_engine import RULE_PACK_HASH
from math_engine import __version__ as ENGINE_VERSION
from math_engine.ast.hashing import ast_hash
from math_engine.context.conventions import resolve_conventions
from math_engine.parser.builder import LatexParseError, parse_latex
from math_engine.parser.security_guard import SecurityGuardError, SecurityLimits
from math_engine.rules.engine import detect_module_and_operation
from math_engine.serializer.solution_serializer import build_solution_document
from shared_schemas import (
    DimensionalErrorDetail,
    JobAcceptedResponse,
    SolutionDocument,
    SolveRequest,
)

router = APIRouter(tags=["solve"])


def _select_pool(module: str, operation: str) -> Literal["fast", "heavy"]:
    if module in {"multivar", "special_functions", "transforms"}:
        return "heavy"
    if operation in {"definite_integral", "indefinite_integral", "fourier", "laplace", "z"}:
        return "heavy"
    return "fast"


@router.post(
    "/solve",
    response_model=SolutionDocument | JobAcceptedResponse,
    responses={
        200: {"model": SolutionDocument},
        202: {"model": JobAcceptedResponse},
    },
)
async def solve(
    payload: SolveRequest,
    request: Request,
    response: Response,
) -> SolutionDocument | JobAcceptedResponse:
    settings = get_settings()
    identity_provider: IdentityProvider = request.app.state.identity_provider
    rate_limiter: RateLimitPolicy = request.app.state.rate_limiter
    feature_gate: FeatureGate = request.app.state.feature_gate
    redis_client: Redis = request.app.state.redis_client
    arq_pool: ArqRedis = request.app.state.arq_pool

    identity = await identity_provider.resolve(request)
    client_host = request.client.host if request.client else "unknown"
    if not await rate_limiter.check_allowed(client_host):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
        )
    if not await feature_gate.is_enabled(payload.module, identity):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Feature disabled")

    limits = SecurityLimits(
        max_latex_length=settings.max_latex_length,
        max_ast_depth=settings.max_ast_depth,
        max_unique_symbols=settings.max_unique_symbols,
        max_matrix_size=settings.max_matrix_size,
    )

    try:
        ast_node = parse_latex(payload.latex_input, limits=limits)
    except SecurityGuardError as exc:
        fp = f"sha256:{hashlib.sha256(payload.latex_input.encode('utf-8')).hexdigest()[:16]}"
        return build_solution_document(
            engine_version=ENGINE_VERSION,
            rule_pack_hash=RULE_PACK_HASH,
            request_fingerprint=fp,
            status="parse_error",
            raw_latex=payload.latex_input,
            canonical_latex=payload.latex_input,
            module=payload.module if payload.module != "auto" else "unknown",
            operation=payload.operation or "parse",
            assumptions=list(payload.assumptions),
            conventions=payload.conventions,
            detail_level=payload.detail_level,
            result_latex=None,
            steps=[],
            methods_used=[],
            final_check_status="failed",
            all_steps_verified=False,
            max_numeric_error=None,
            execution_ms=0,
            worker_pool="inline_guard",
            fallback_used=False,
            error=DimensionalErrorDetail(
                code=exc.code,
                message_key=exc.message_key,
                message_params=exc.message_params,
            ),
        )
    except LatexParseError as exc:
        fp = f"sha256:{hashlib.sha256(payload.latex_input.encode('utf-8')).hexdigest()[:16]}"
        return build_solution_document(
            engine_version=ENGINE_VERSION,
            rule_pack_hash=RULE_PACK_HASH,
            request_fingerprint=fp,
            status="parse_error",
            raw_latex=payload.latex_input,
            canonical_latex=payload.latex_input,
            module=payload.module if payload.module != "auto" else "unknown",
            operation=payload.operation or "parse",
            assumptions=list(payload.assumptions),
            conventions=payload.conventions,
            detail_level=payload.detail_level,
            result_latex=None,
            steps=[],
            methods_used=[],
            final_check_status="failed",
            all_steps_verified=False,
            max_numeric_error=None,
            execution_ms=0,
            worker_pool="inline_guard",
            fallback_used=False,
            error=DimensionalErrorDetail(
                code="INVALID_LATEX_SYNTAX",
                message_key="errors.parse.invalid_syntax",
                message_params={"position": exc.position},
            ),
        )

    detected_module, detected_op = detect_module_and_operation(
        ast_node, payload.module, payload.operation
    )
    explicit_imag = "imaginary_unit" in payload.conventions.model_fields_set
    effective_conventions = resolve_conventions(
        payload.conventions,
        detected_module,
        explicit_imaginary_unit=explicit_imag,
    )
    cache_key = build_cache_key(
        engine_version=ENGINE_VERSION,
        rule_pack_hash=RULE_PACK_HASH,
        module=detected_module,
        operation=detected_op,
        canonical_ast_hash=ast_hash(ast_node),
        assumptions=list(payload.assumptions),
        conventions=effective_conventions,
        detail_level=payload.detail_level,
    )

    cache = RedisSolutionCache(redis_client)
    cached = await cache.get(cache_key)
    if cached is not None:
        return cached

    pool_name = _select_pool(detected_module, detected_op)
    queue_name = "arq:queue:fast" if pool_name == "fast" else "arq:queue:heavy"
    job_id = uuid.uuid4().hex
    job_store = JobStore(redis_client)

    await cache.acquire_single_flight(cache_key, ttl_sec=35)
    await job_store.set_state(job_id, "queued")
    await job_store.publish_event(job_id, "queued", {"status": "queued", "pool": pool_name})

    request_dict = payload.model_dump()
    request_dict["conventions"] = effective_conventions.model_dump()

    await arq_pool.enqueue_job(
        "solve_task",
        job_id,
        request_dict,
        cache_key,
        pool_name,
        _job_id=job_id,
        _queue_name=queue_name,
    )

    if pool_name == "fast" and settings.sync_fast_path_sec > 0:
        deadline = time.monotonic() + settings.sync_fast_path_sec
        while time.monotonic() < deadline:
            state = await job_store.get_state(job_id)
            if state is not None and state.status == "completed" and state.result is not None:
                return state.result
            if state is not None and state.status in ("failed", "cancelled"):
                break
            await asyncio.sleep(0.05)

    response.status_code = status.HTTP_202_ACCEPTED
    return JobAcceptedResponse(
        job_id=job_id,
        status="queued",
        status_url=f"/api/v1/jobs/{job_id}",
        events_url=f"/api/v1/jobs/{job_id}/events",
    )
