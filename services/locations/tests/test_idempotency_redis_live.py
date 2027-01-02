"""Runs the real Lua scripts of RedisIdempotencyStore against a real Redis server.

Skipped unless `IDEMPOTENCY_TEST_REDIS_URL` is set (for example `redis://localhost:6379/15`),
so the default test run needs no infrastructure. The database it points at is flushed.
"""

from __future__ import annotations

import asyncio
import os

import pytest

from app.idempotency import AcquireOutcome, RedisIdempotencyStore, StoredResponse

REDIS_URL = os.environ.get("IDEMPOTENCY_TEST_REDIS_URL")
pytestmark = pytest.mark.skipif(REDIS_URL is None, reason="IDEMPOTENCY_TEST_REDIS_URL not set")

RESPONSE = StoredResponse(201, {"location": "/reports/r1"}, b'{"id":"r1"}')


async def _fresh_store() -> tuple[RedisIdempotencyStore, object]:
    import redis.asyncio as aioredis

    assert REDIS_URL is not None
    client = aioredis.from_url(REDIS_URL, decode_responses=True)
    await client.flushdb()
    return RedisIdempotencyStore(client), client  # type: ignore[arg-type]


def test_lock_lifecycle_against_real_redis() -> None:
    async def _run() -> None:
        store, client = await _fresh_store()
        try:
            owner = await store.acquire("k", "h", 30)
            assert owner.outcome is AcquireOutcome.ACQUIRED and owner.token
            assert (await store.acquire("k", "h", 30)).outcome is AcquireOutcome.IN_PROGRESS
            assert (
                await store.acquire("k", "other", 30)
            ).outcome is AcquireOutcome.PAYLOAD_MISMATCH

            assert await store.extend("k", 30, token="not-the-owner") is False
            assert await store.extend("k", 30, token=owner.token) is True

            assert await store.complete("k", "h", RESPONSE, 60, token="not-the-owner") is False
            assert await store.complete("k", "h", RESPONSE, 60, token=owner.token) is True

            replay = await store.acquire("k", "h", 30)
            assert replay.outcome is AcquireOutcome.REPLAY and replay.response == RESPONSE
            # a finished record is never extended, released or overwritten by a stale token
            assert await store.extend("k", 30, token=owner.token) is False
            assert await store.release("k", token=owner.token) is False
            assert await store.complete("k", "h", RESPONSE, 60, token=owner.token) is False
        finally:
            await client.aclose()  # type: ignore[attr-defined]

    asyncio.run(_run())


def test_takeover_after_expiry_and_stale_owner_is_rejected() -> None:
    async def _run() -> None:
        store, client = await _fresh_store()
        try:
            first = await store.acquire("k", "h", 1)
            assert first.token
            await asyncio.sleep(1.2)
            second = await store.acquire("k", "h", 30)
            assert second.outcome is AcquireOutcome.ACQUIRED and second.token

            assert await store.complete("k", "h", RESPONSE, 60, token=first.token) is False
            assert await store.release("k", token=first.token) is False
            assert (await store.acquire("k", "h", 30)).outcome is AcquireOutcome.IN_PROGRESS
            assert await store.release("k", token=second.token) is True
        finally:
            await client.aclose()  # type: ignore[attr-defined]

    asyncio.run(_run())


def test_complete_writes_when_lock_lapsed_and_nobody_took_over() -> None:
    async def _run() -> None:
        store, client = await _fresh_store()
        try:
            first = await store.acquire("k", "h", 1)
            assert first.token
            await asyncio.sleep(1.2)
            assert await store.complete("k", "h", RESPONSE, 60, token=first.token) is True
            assert (await store.acquire("k", "h", 30)).outcome is AcquireOutcome.REPLAY
        finally:
            await client.aclose()  # type: ignore[attr-defined]

    asyncio.run(_run())


def test_concurrent_acquire_has_exactly_one_winner() -> None:
    async def _run() -> None:
        store, client = await _fresh_store()
        try:
            results = await asyncio.gather(*(store.acquire("k", "h", 30) for _ in range(25)))
            outcomes = [r.outcome for r in results]
            assert outcomes.count(AcquireOutcome.ACQUIRED) == 1
            assert outcomes.count(AcquireOutcome.IN_PROGRESS) == 24
        finally:
            await client.aclose()  # type: ignore[attr-defined]

    asyncio.run(_run())
