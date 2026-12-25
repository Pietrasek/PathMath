"""API tests verifying language-independent Redis cache sharing, conventions, SSE, and cancel."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.middleware.feature_gate import AllowAllFeatureGate
from app.middleware.identity import AnonymousIdentityProvider
from app.middleware.rate_limit import AntiDoSRedisRateLimiter
from app.queue.tasks import solve_task
from shared_schemas import SolutionDocument


class _FakePipeline:
    def __init__(self, redis: _FakeRedis) -> None:
        self._redis = redis
        self._ops: list[tuple[str, tuple[Any, ...]]] = []

    def rpush(self, key: str, value: str) -> _FakePipeline:
        self._ops.append(("rpush", (key, value)))
        return self

    def expire(self, key: str, _ttl: int) -> _FakePipeline:
        self._ops.append(("expire", (key,)))
        return self

    def publish(self, channel: str, message: str) -> _FakePipeline:
        self._ops.append(("publish", (channel, message)))
        return self

    async def execute(self) -> list[Any]:
        out: list[Any] = []
        for op, args in self._ops:
            if op == "rpush":
                key, value = args
                self._redis.lists.setdefault(key, []).append(value.encode("utf-8"))
                out.append(len(self._redis.lists[key]))
            elif op == "expire":
                out.append(True)
            elif op == "publish":
                channel, message = args
                for q in self._redis.subscribers.get(channel, []):
                    await q.put({"data": message.encode("utf-8")})
                out.append(len(self._redis.subscribers.get(channel, [])))
        self._ops.clear()
        return out


class _FakePubSub:
    def __init__(self, redis: _FakeRedis) -> None:
        self._redis = redis
        self._channels: list[str] = []
        self._queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    async def subscribe(self, channel: str) -> None:
        self._channels.append(channel)
        self._redis.subscribers.setdefault(channel, []).append(self._queue)

    async def get_message(
        self,
        *,
        ignore_subscribe_messages: bool = True,
        timeout: float = 1.0,
    ) -> dict[str, Any] | None:
        _ = ignore_subscribe_messages
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=timeout)
        except TimeoutError:
            return None

    async def unsubscribe(self, channel: str) -> None:
        subs = self._redis.subscribers.get(channel, [])
        if self._queue in subs:
            subs.remove(self._queue)

    async def aclose(self) -> None:
        return


class _FakeRedis:
    def __init__(self) -> None:
        self.kv: dict[str, bytes] = {}
        self.lists: dict[str, list[bytes]] = {}
        self.subscribers: dict[str, list[asyncio.Queue[dict[str, Any]]]] = {}

    async def ping(self) -> bool:
        return True

    async def get(self, key: str) -> bytes | None:
        return self.kv.get(key)

    async def set(
        self,
        key: str,
        value: str | bytes,
        *,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool:
        _ = ex
        if nx and key in self.kv:
            return False
        self.kv[key] = value.encode("utf-8") if isinstance(value, str) else value
        return True

    async def delete(self, key: str) -> int:
        return 1 if self.kv.pop(key, None) is not None else 0

    async def incr(self, key: str) -> int:
        cur = int(self.kv.get(key, b"0"))
        cur += 1
        self.kv[key] = str(cur).encode("utf-8")
        return cur

    async def expire(self, _key: str, _ttl: int) -> bool:
        return True

    async def lrange(self, key: str, start: int, end: int) -> list[bytes]:
        items = self.lists.get(key, [])
        if end == -1:
            return items[start:]
        return items[start : end + 1]

    def pipeline(self) -> _FakePipeline:
        return _FakePipeline(self)

    def pubsub(self) -> _FakePubSub:
        return _FakePubSub(self)

    async def aclose(self) -> None:
        return


class _FakeArqPool:
    def __init__(self, fake_redis: _FakeRedis, *, run_immediately: bool = True) -> None:
        self._redis = fake_redis
        self._run_immediately = run_immediately
        self.enqueued: list[tuple[Any, ...]] = []

    async def enqueue_job(self, _func_name: str, *args: Any, **_kwargs: Any) -> None:
        self.enqueued.append(args)
        if self._run_immediately:
            job_id, request_dict, cache_key, pool_name = args
            asyncio.create_task(
                solve_task(
                    {"redis_client": self._redis}, job_id, request_dict, cache_key, pool_name
                )
            )

    async def aclose(self) -> None:
        return


@pytest.fixture
def fake_app_factory() -> Any:
    def _make(*, run_immediately: bool = True) -> tuple[Any, _FakeRedis, _FakeArqPool]:
        app = create_app()
        fake_redis = _FakeRedis()
        fake_arq = _FakeArqPool(fake_redis, run_immediately=run_immediately)
        app.state.redis_client = fake_redis
        app.state.arq_pool = fake_arq
        app.state.identity_provider = AnonymousIdentityProvider()
        app.state.rate_limiter = AntiDoSRedisRateLimiter(fake_redis, max_requests_per_minute=120)
        app.state.feature_gate = AllowAllFeatureGate()
        return app, fake_redis, fake_arq

    return _make


async def test_conventions_endpoint_returns_1a_defaults(fake_app_factory: Any) -> None:
    app, _redis, _arq = fake_app_factory()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/v1/conventions")
    assert resp.status_code == 200
    body = resp.json()
    assert body["defaults"]["fourier"] == "physics_angular"
    assert body["defaults"]["spherical"] == "iso_physics"
    assert body["defaults"]["imaginary_unit"] == "i"
    assert body["defaults"]["log_base"] == "ln"
    assert "rlc" in body["physical_presets"]


async def test_solve_shares_cache_between_pl_and_en(
    fake_app_factory: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SYNC_FAST_PATH_SEC", "8.0")
    app, _redis, _arq = fake_app_factory(run_immediately=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        pl_resp = await client.post(
            "/api/v1/solve",
            json={
                "latex_input": r"\frac{2 + 4}{8}",
                "detail_level": "detailed",
                "client_locale": "pl",
            },
        )
        assert pl_resp.status_code == 200
        pl_doc = SolutionDocument.model_validate(pl_resp.json())
        assert pl_doc.status == "solved"
        assert pl_doc.diagnostics.cache_hit is False

        en_resp = await client.post(
            "/api/v1/solve",
            json={
                "latex_input": r"\frac{2 + 4}{8}",
                "detail_level": "detailed",
                "client_locale": "en",
            },
        )
        assert en_resp.status_code == 200
        en_doc = SolutionDocument.model_validate(en_resp.json())
        assert en_doc.diagnostics.cache_hit is True
        assert en_doc.diagnostics.worker_pool == "cache"
        assert en_doc.result == pl_doc.result


async def test_async_job_sse_and_cancel(fake_app_factory: Any) -> None:
    app, fake_redis, _arq = fake_app_factory(run_immediately=False)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Heavy module returns HTTP 202 immediately with job_id and SSE URL.
        resp = await client.post(
            "/api/v1/solve",
            json={
                "latex_input": r"\mathcal{F}\{e^{-t}\}",
                "module": "transforms",
                "client_locale": "pl",
            },
        )
        assert resp.status_code == 202
        accepted = resp.json()
        job_id = accepted["job_id"]

        # Cancel job via DELETE /api/v1/jobs/{job_id}.
        del_resp = await client.delete(f"/api/v1/jobs/{job_id}")
        assert del_resp.status_code == 202
        assert del_resp.json()["status"] == "cancelled"

        # SSE stream replays queued + cancelled terminal event cleanly.
        events: list[str] = []
        async with client.stream("GET", f"/api/v1/jobs/{job_id}/events") as stream:
            assert stream.status_code == 200
            async for line in stream.aiter_lines():
                if line.startswith("event: "):
                    events.append(line.removeprefix("event: ").strip())
                if line.startswith("data: "):
                    parsed = json.loads(line.removeprefix("data: "))
                    if parsed.get("status") == "cancelled":
                        break
        assert "queued" in events
        assert "cancelled" in events

        # Cancelled job running in task exits cleanly without hanging.
        state = await client.get(f"/api/v1/jobs/{job_id}")
        assert state.json()["status"] == "cancelled"
        assert await fake_redis.get(f"job:cancel:{job_id}") == b"1"
