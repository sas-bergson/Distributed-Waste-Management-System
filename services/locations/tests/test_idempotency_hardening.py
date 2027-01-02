"""Hardening tests for Feature 20: lock ownership, lock renewal, query scoping, bad records.

Each test pins down a way the first version of the middleware could process one request twice
or lose a stored response. They run against both stores through the same assertions.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI, Request, Response

from app.idempotency import (
    IDEMPOTENCY_HEADER,
    REPLAYED_HEADER,
    AcquireOutcome,
    IdempotencyMiddleware,
    IdempotencyStore,
    InMemoryIdempotencyStore,
    RedisIdempotencyStore,
    StoredResponse,
    build_storage_key,
    normalize_query,
)
from tests.fake_redis import FakeAsyncRedis

BODY = {"latitude": 3.848, "longitude": 11.5021, "amount_bucket": "high", "waste_type": "household"}
AUTH = {"Authorization": "Bearer eyJhbGciOiJSUzI1NiJ9.eyJ0ZW5hbnRfaWQiOiJ0MSIsInN1YiI6ImExIn0.x"}
RESPONSE = StoredResponse(201, {"content-type": "application/json"}, b'{"id":"r1"}')

StoreFactory = Callable[[list[float]], IdempotencyStore]


def _memory_store(now: list[float]) -> IdempotencyStore:
    return InMemoryIdempotencyStore(clock=lambda: now[0])


def _redis_store(now: list[float]) -> IdempotencyStore:
    return RedisIdempotencyStore(FakeAsyncRedis(clock=lambda: now[0]))


@pytest.fixture(params=[_memory_store, _redis_store], ids=["memory", "redis-fake"])
def store_factory(request: pytest.FixtureRequest) -> StoreFactory:
    factory: StoreFactory = request.param
    return factory


# --- lock ownership -------------------------------------------------------------------------


def test_stale_owner_cannot_overwrite_the_request_that_took_over(
    store_factory: StoreFactory,
) -> None:
    async def _run() -> None:
        now = [100.0]
        store = store_factory(now)
        first = await store.acquire("k", "hash", 30)
        assert first.outcome is AcquireOutcome.ACQUIRED and first.token

        now[0] += 31  # first request's lock lapsed while its handler was still running
        second = await store.acquire("k", "hash", 30)
        assert second.outcome is AcquireOutcome.ACQUIRED and second.token
        assert second.token != first.token

        stale = StoredResponse(201, {}, b'{"id":"from-the-slow-request"}')
        assert await store.complete("k", "hash", stale, 60, token=first.token) is False
        assert await store.release("k", token=first.token) is False

        # the new owner is still in charge and its own completion wins
        assert (await store.acquire("k", "hash", 30)).outcome is AcquireOutcome.IN_PROGRESS
        assert await store.complete("k", "hash", RESPONSE, 60, token=second.token) is True
        replay = await store.acquire("k", "hash", 30)
        assert replay.outcome is AcquireOutcome.REPLAY
        assert replay.response == RESPONSE

    asyncio.run(_run())


def test_owner_can_complete_after_its_own_lock_lapsed_if_nobody_took_over(
    store_factory: StoreFactory,
) -> None:
    async def _run() -> None:
        now = [100.0]
        store = store_factory(now)
        first = await store.acquire("k", "hash", 30)
        assert first.token
        now[0] += 31  # lock lapsed, but no retry arrived in the meantime

        assert await store.complete("k", "hash", RESPONSE, 60, token=first.token) is True
        assert (await store.acquire("k", "hash", 30)).outcome is AcquireOutcome.REPLAY

    asyncio.run(_run())


def test_extend_only_works_for_the_current_owner(store_factory: StoreFactory) -> None:
    async def _run() -> None:
        now = [100.0]
        store = store_factory(now)
        first = await store.acquire("k", "hash", 30)
        assert first.token
        assert await store.extend("k", 30, token=first.token) is True
        assert await store.extend("k", 30, token="someone-else") is False

        now[0] += 25
        assert await store.extend("k", 30, token=first.token) is True
        now[0] += 25  # 50s after acquire: alive only because of the renewal
        assert (await store.acquire("k", "hash", 30)).outcome is AcquireOutcome.IN_PROGRESS

        now[0] += 31
        assert await store.extend("k", 30, token=first.token) is False

    asyncio.run(_run())


def test_release_frees_the_key_for_the_owner(store_factory: StoreFactory) -> None:
    async def _run() -> None:
        store = store_factory([0.0])
        first = await store.acquire("k", "hash", 30)
        assert first.token
        assert await store.release("k", token=first.token) is True
        assert (await store.acquire("k", "hash", 30)).outcome is AcquireOutcome.ACQUIRED

    asyncio.run(_run())


# --- lock renewal (heartbeat) ---------------------------------------------------------------


def _slow_app(
    store: IdempotencyStore, *, hold_seconds: float, **middleware: Any
) -> tuple[FastAPI, list[str]]:
    created: list[str] = []
    entered = asyncio.Event()
    app = FastAPI()
    app.state.entered = entered
    app.add_middleware(IdempotencyMiddleware, store=store, lock_ttl_seconds=1, **middleware)

    @app.post("/reports", status_code=201)
    async def create_report(response: Response) -> dict[str, str]:
        entered.set()
        await asyncio.sleep(hold_seconds)
        report_id = str(uuid4())
        created.append(report_id)
        response.headers["Location"] = f"/reports/{report_id}"
        return {"id": report_id}

    return app, created


async def _duplicate_during_slow_request(app: FastAPI) -> tuple[httpx.Response, httpx.Response]:
    headers = {**AUTH, IDEMPOTENCY_HEADER: "slow-handler-key"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        first = asyncio.create_task(client.post("/reports", json=BODY, headers=headers))
        await app.state.entered.wait()
        await asyncio.sleep(1.2)  # longer than the 1s lock: it would have lapsed by now
        duplicate = await client.post("/reports", json=BODY, headers=headers)
        return await first, duplicate


def test_heartbeat_keeps_the_lock_for_handlers_slower_than_the_lock_ttl() -> None:
    async def _run() -> None:
        app, created = _slow_app(
            InMemoryIdempotencyStore(), hold_seconds=1.6, lock_refresh_seconds=0.2
        )
        first, duplicate = await _duplicate_during_slow_request(app)

        assert duplicate.status_code == 409
        assert first.status_code == 201
        assert len(created) == 1

    asyncio.run(_run())


def test_without_heartbeat_the_lock_lapses_and_the_operation_runs_twice() -> None:
    """Shows the failure the heartbeat prevents (refresh 0 = the original behaviour)."""

    async def _run() -> None:
        app, created = _slow_app(
            InMemoryIdempotencyStore(), hold_seconds=1.6, lock_refresh_seconds=0
        )
        first, duplicate = await _duplicate_during_slow_request(app)

        assert duplicate.status_code == 201  # the duplicate was let through
        assert len(created) == 2
        assert first.status_code == 201

    asyncio.run(_run())


def test_late_first_response_does_not_replace_the_takeover_response() -> None:
    async def _run() -> None:
        app, created = _slow_app(
            InMemoryIdempotencyStore(), hold_seconds=1.6, lock_refresh_seconds=0
        )
        first, duplicate = await _duplicate_during_slow_request(app)
        headers = {**AUTH, IDEMPOTENCY_HEADER: "slow-handler-key"}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            replay = await client.post("/reports", json=BODY, headers=headers)

        # the duplicate finished last and owns the stored record; the slow first one must not
        # have clobbered it when it completed
        assert replay.headers[REPLAYED_HEADER] == "true"
        assert replay.json() == duplicate.json()
        assert first.json() != duplicate.json()
        assert len(created) == 2

    asyncio.run(_run())


# --- query string scoping -------------------------------------------------------------------


def test_normalize_query_ignores_parameter_order() -> None:
    assert normalize_query("b=2&a=1") == normalize_query("a=1&b=2") == "a=1&b=2"
    assert normalize_query("") == ""


def test_storage_key_changes_with_query_but_not_with_its_order() -> None:
    base: dict[str, Any] = {
        "tenant_id": "t1",
        "actor_id": "a1",
        "method": "POST",
        "path": "/reports",
        "idempotency_key": "k",
    }
    plain = build_storage_key(**base)
    assert build_storage_key(**base, query="dry_run=true") != plain
    assert build_storage_key(**base, query="a=1&b=2") == build_storage_key(**base, query="b=2&a=1")


def test_same_key_with_different_query_is_a_different_operation() -> None:
    async def _run() -> None:
        created: list[str] = []
        app = FastAPI()
        app.add_middleware(IdempotencyMiddleware, store=InMemoryIdempotencyStore())

        @app.post("/reports", status_code=201)
        async def create_report(request: Request) -> dict[str, str]:
            report_id = str(uuid4())
            created.append(report_id)
            return {"id": report_id, "query": request.url.query}

        headers = {**AUTH, IDEMPOTENCY_HEADER: "query-scope-key"}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            a = await client.post("/reports?dry_run=true", json=BODY, headers=headers)
            b = await client.post("/reports?dry_run=false", json=BODY, headers=headers)
            a_again = await client.post("/reports?dry_run=true", json=BODY, headers=headers)

        assert a.headers[REPLAYED_HEADER] == "false"
        assert b.headers[REPLAYED_HEADER] == "false"
        assert a_again.headers[REPLAYED_HEADER] == "true"
        assert a_again.json() == a.json()
        assert len(created) == 2

    asyncio.run(_run())


# --- unreadable records ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "garbage",
    [
        "not json at all",
        "[]",
        json.dumps({"state": "completed"}),  # missing payload_hash
        json.dumps({"state": "completed", "payload_hash": "h", "status_code": "x"}),
    ],
)
def test_unreadable_redis_record_is_replaced_instead_of_failing_with_500(garbage: str) -> None:
    async def _run() -> None:
        redis = FakeAsyncRedis()
        store = RedisIdempotencyStore(redis)
        key = build_storage_key(
            tenant_id="t1",
            actor_id="a1",
            method="POST",
            path="/reports",
            idempotency_key="corrupted-record-key",
        )
        redis.data[key] = garbage

        app = FastAPI()
        app.add_middleware(IdempotencyMiddleware, store=store)

        @app.post("/reports", status_code=201)
        async def create_report() -> dict[str, str]:
            return {"id": "r1"}

        headers = {**AUTH, IDEMPOTENCY_HEADER: "corrupted-record-key"}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            resp = await client.post("/reports", json=BODY, headers=headers)
            replay = await client.post("/reports", json=BODY, headers=headers)

        assert resp.status_code == 201
        assert resp.headers[REPLAYED_HEADER] == "false"
        assert replay.headers[REPLAYED_HEADER] == "true"

    asyncio.run(_run())


# --- key encoding ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (("a:b", "c", "/reports"), ("a", "b:c", "/reports")),
        (("a", "b", "/x:y"), ("a", "b:/x", "y")),
        (("t%3A1", "c", "/reports"), ("t:1", "c", "/reports")),
    ],
)
def test_tenant_actor_and_path_cannot_be_shifted_across_the_separator(
    first: tuple[str, str, str], second: tuple[str, str, str]
) -> None:
    def key(parts: tuple[str, str, str]) -> str:
        return build_storage_key(
            tenant_id=parts[0],
            actor_id=parts[1],
            method="POST",
            path=parts[2],
            idempotency_key="same-client-key",
        )

    assert key(first) != key(second)


def test_colliding_looking_tenants_do_not_replay_each_others_response() -> None:
    async def _run() -> None:
        created: list[str] = []

        def scope(request: Request) -> tuple[str, str]:
            tenant, _, actor = request.headers["x-test-scope"].partition("|")
            return tenant, actor

        app = FastAPI()
        app.add_middleware(
            IdempotencyMiddleware, store=InMemoryIdempotencyStore(), scope_resolver=scope
        )

        @app.post("/reports", status_code=201)
        async def create_report() -> dict[str, str]:
            report_id = str(uuid4())
            created.append(report_id)
            return {"id": report_id}

        base = {IDEMPOTENCY_HEADER: "shared-key"}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await client.post(
                "/reports", json=BODY, headers={**base, "X-Test-Scope": "a:b|c"}
            )
            second = await client.post(
                "/reports", json=BODY, headers={**base, "X-Test-Scope": "a|b:c"}
            )

        assert first.headers[REPLAYED_HEADER] == "false"
        assert second.headers[REPLAYED_HEADER] == "false"
        assert first.json()["id"] != second.json()["id"]
        assert len(created) == 2

    asyncio.run(_run())


def _identity_app(*, require_identity: bool) -> tuple[FastAPI, list[int]]:
    app = FastAPI()
    created: list[int] = []

    @app.post("/reports", status_code=201)
    async def create_report() -> dict[str, int]:
        created.append(1)
        return {"n": len(created)}

    app.add_middleware(
        IdempotencyMiddleware,
        store=InMemoryIdempotencyStore(),
        require_identity=require_identity,
    )
    return app, created


def test_require_identity_refuses_unidentified_callers() -> None:
    async def run() -> None:
        app, created = _identity_app(require_identity=True)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
            resp = await client.post("/reports", headers={IDEMPOTENCY_HEADER: "key-anon-0001"})
        assert resp.status_code == 401
        assert resp.headers["content-type"].startswith("application/problem+json")
        assert created == []

    asyncio.run(run())


def test_require_identity_is_off_by_default() -> None:
    async def run() -> None:
        app, created = _identity_app(require_identity=False)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
            first = await client.post("/reports", headers={IDEMPOTENCY_HEADER: "key-anon-0002"})
            second = await client.post("/reports", headers={IDEMPOTENCY_HEADER: "key-anon-0002"})
        assert first.status_code == 201
        assert second.headers[REPLAYED_HEADER] == "true"
        assert created == [1]

    asyncio.run(run())
