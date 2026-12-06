"""Unit and ASGI contract tests for Feature 20 (`20/IMP` — Idempotency)."""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from app.idempotency import (
    IDEMPOTENCY_HEADER,
    REPLAYED_HEADER,
    IdempotencyMiddleware,
    IdempotencyStore,
    InMemoryIdempotencyStore,
    RedisIdempotencyStore,
)


class ReportPayload(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    amount_bucket: str
    waste_type: str


def _fake_jwt(tenant_id: str = "yaounde-1", sub: str = "agent-01") -> str:
    header = base64.urlsafe_b64encode(b'{"alg":"RS256","typ":"JWT"}').decode("ascii").rstrip("=")
    claims = json.dumps({"tenant_id": tenant_id, "sub": sub}).encode("utf-8")
    payload = base64.urlsafe_b64encode(claims).decode("ascii").rstrip("=")
    return f"{header}.{payload}.sig"


class FakeAsyncRedis:
    """Minimal async Redis test double implementing SET NX EX, GET, and DELETE."""

    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.ttls: dict[str, int | None] = {}

    async def set(
        self, name: str, value: str, *, nx: bool = False, ex: int | None = None
    ) -> bool | None:
        if nx and name in self.data:
            return None
        self.data[name] = value
        self.ttls[name] = ex
        return True

    async def get(self, name: str) -> str | None:
        return self.data.get(name)

    async def delete(self, *names: str) -> int:
        removed = 0
        for key in names:
            if key in self.data:
                del self.data[key]
                self.ttls.pop(key, None)
                removed += 1
        return removed


def _build_app(
    store: IdempotencyStore,
    *,
    ttl_seconds: int = 86_400,
    pause_event: asyncio.Event | None = None,
    entered_event: asyncio.Event | None = None,
    fail_next: list[bool] | None = None,
) -> tuple[FastAPI, list[dict[str, Any]]]:
    created: list[dict[str, Any]] = []
    app = FastAPI()
    app.add_middleware(IdempotencyMiddleware, store=store, ttl_seconds=ttl_seconds)

    @app.post("/reports", status_code=201)
    async def create_report(body: ReportPayload, response: Response) -> dict[str, Any]:
        if entered_event is not None:
            entered_event.set()
        if pause_event is not None:
            await pause_event.wait()
        if fail_next and fail_next.pop(0):
            raise HTTPException(status_code=503, detail="PostGIS temporarily unavailable")

        report_id = str(uuid4())
        record = {
            "id": report_id,
            "latitude": body.latitude,
            "longitude": body.longitude,
            "amount_bucket": body.amount_bucket,
            "waste_type": body.waste_type,
            "version": 1,
        }
        created.append(record)
        response.headers["Location"] = f"/reports/{report_id}"
        response.headers["ETag"] = '"1"'
        return record

    return app, created


SAMPLE_BODY = {
    "latitude": 3.848,
    "longitude": 11.5021,
    "amount_bucket": "high",
    "waste_type": "household",
}


def test_post_without_idempotency_key_creates_duplicate_reports() -> None:
    async def _run() -> None:
        app, created = _build_app(InMemoryIdempotencyStore())
        headers = {"Authorization": f"Bearer {_fake_jwt()}"}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            r1 = await client.post("/reports", json=SAMPLE_BODY, headers=headers)
            r2 = await client.post("/reports", json=SAMPLE_BODY, headers=headers)

        assert r1.status_code == 201
        assert r2.status_code == 201
        assert r1.json()["id"] != r2.json()["id"]
        assert REPLAYED_HEADER not in r1.headers
        assert len(created) == 2

    asyncio.run(_run())


def test_retry_with_same_key_and_reordered_json_replays_exact_201() -> None:
    async def _run() -> None:
        app, created = _build_app(InMemoryIdempotencyStore())
        headers = {
            "Authorization": f"Bearer {_fake_jwt()}",
            IDEMPOTENCY_HEADER: "01JEDWMS7G8X2Q4K9R5V6N3P1Z",
        }
        reordered_raw = (
            b'{"waste_type":"household","amount_bucket":"high",'
            b'"longitude":11.5021,"latitude":3.848}'
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await client.post("/reports", json=SAMPLE_BODY, headers=headers)
            second = await client.post(
                "/reports",
                content=reordered_raw,
                headers={**headers, "Content-Type": "application/json"},
            )

        assert first.status_code == 201
        assert first.headers[REPLAYED_HEADER] == "false"
        assert second.status_code == 201
        assert second.headers[REPLAYED_HEADER] == "true"
        assert second.headers["Location"] == first.headers["Location"]
        assert second.headers["ETag"] == '"1"'
        assert second.json() == first.json()
        assert len(created) == 1

    asyncio.run(_run())


def test_reusing_key_with_modified_payload_returns_422_problem_details() -> None:
    async def _run() -> None:
        app, created = _build_app(InMemoryIdempotencyStore())
        headers = {
            "Authorization": f"Bearer {_fake_jwt()}",
            IDEMPOTENCY_HEADER: "key-payload-mismatch-01",
        }
        altered = {**SAMPLE_BODY, "amount_bucket": "overflow"}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await client.post("/reports", json=SAMPLE_BODY, headers=headers)
            conflict = await client.post("/reports", json=altered, headers=headers)

        assert first.status_code == 201
        assert conflict.status_code == 422
        assert conflict.headers["content-type"].startswith("application/problem+json")
        problem = conflict.json()
        assert problem["type"] == "https://dwms.example/problems/idempotency-payload-mismatch"
        assert len(created) == 1

    asyncio.run(_run())


def test_concurrent_in_flight_duplicate_returns_409_with_retry_after() -> None:
    async def _run() -> None:
        pause = asyncio.Event()
        entered = asyncio.Event()
        app, created = _build_app(
            InMemoryIdempotencyStore(), pause_event=pause, entered_event=entered
        )
        headers = {
            "Authorization": f"Bearer {_fake_jwt()}",
            IDEMPOTENCY_HEADER: "key-concurrent-flight-01",
        }
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first_task = asyncio.create_task(
                client.post("/reports", json=SAMPLE_BODY, headers=headers)
            )
            await entered.wait()
            concurrent = await client.post("/reports", json=SAMPLE_BODY, headers=headers)
            pause.set()
            first = await first_task

        assert concurrent.status_code == 409
        assert concurrent.headers["Retry-After"] == "1"
        assert concurrent.json()["type"] == "https://dwms.example/problems/idempotency-in-progress"
        assert first.status_code == 201
        assert len(created) == 1

    asyncio.run(_run())


@pytest.mark.parametrize("bad_key", ["", "   ", "x" * 256, "bad key with spaces", "bad\tkey"])
def test_invalid_idempotency_key_header_returns_422(bad_key: str) -> None:
    async def _run() -> None:
        app, created = _build_app(InMemoryIdempotencyStore())
        headers = {
            "Authorization": f"Bearer {_fake_jwt()}",
            IDEMPOTENCY_HEADER: bad_key,
        }
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            resp = await client.post("/reports", json=SAMPLE_BODY, headers=headers)

        assert resp.status_code == 422
        assert resp.json()["errors"][0]["field"] == IDEMPOTENCY_HEADER
        assert len(created) == 0

    asyncio.run(_run())


def test_raw_latin1_non_ascii_header_bytes_return_422() -> None:
    async def _run() -> None:
        app, created = _build_app(InMemoryIdempotencyStore())
        raw_headers = [
            (b"authorization", f"Bearer {_fake_jwt()}".encode("ascii")),
            (b"idempotency-key", b"non-ascii-\xe9"),
            (b"content-type", b"application/json"),
        ]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            req = httpx.Request(
                "POST",
                "http://test/reports",
                headers=raw_headers,
                content=json.dumps(SAMPLE_BODY).encode("utf-8"),
            )
            resp = await client.send(req)

        assert resp.status_code == 422
        assert resp.json()["errors"][0]["field"] == IDEMPOTENCY_HEADER
        assert len(created) == 0

    asyncio.run(_run())


def test_tenant_isolation_and_spoofed_header_protection() -> None:
    async def _run() -> None:
        app, created = _build_app(InMemoryIdempotencyStore())
        shared_key = "shared-client-uuid-001"
        district_a = {
            "Authorization": f"Bearer {_fake_jwt('yaounde-1', 'agent-1')}",
            IDEMPOTENCY_HEADER: shared_key,
        }
        district_b = {
            "Authorization": f"Bearer {_fake_jwt('douala-2', 'agent-1')}",
            "X-Tenant-Id": "yaounde-1",  # Spoofed client header must be ignored
            IDEMPOTENCY_HEADER: shared_key,
        }
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            r_a = await client.post("/reports", json=SAMPLE_BODY, headers=district_a)
            r_b = await client.post("/reports", json=SAMPLE_BODY, headers=district_b)

        assert r_a.status_code == 201
        assert r_b.status_code == 201
        assert r_b.headers[REPLAYED_HEADER] == "false"
        assert r_a.json()["id"] != r_b.json()["id"]
        assert len(created) == 2

    asyncio.run(_run())


def test_5xx_error_releases_lock_so_backoff_retry_succeeds() -> None:
    async def _run() -> None:
        fake_redis = FakeAsyncRedis()
        store = RedisIdempotencyStore(fake_redis)
        app, created = _build_app(store, fail_next=[True, False])
        headers = {
            "Authorization": f"Bearer {_fake_jwt()}",
            IDEMPOTENCY_HEADER: "retry-after-503-key",
        }
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            failed = await client.post("/reports", json=SAMPLE_BODY, headers=headers)
            recovered = await client.post("/reports", json=SAMPLE_BODY, headers=headers)
            replayed = await client.post("/reports", json=SAMPLE_BODY, headers=headers)

        assert failed.status_code == 503
        assert recovered.status_code == 201
        assert recovered.headers[REPLAYED_HEADER] == "false"
        assert replayed.status_code == 201
        assert replayed.headers[REPLAYED_HEADER] == "true"
        assert replayed.json()["id"] == recovered.json()["id"]
        assert len(created) == 1

    asyncio.run(_run())


def test_ttl_expiration_allows_fresh_creation() -> None:
    async def _run() -> None:
        now = 1_000.0
        store = InMemoryIdempotencyStore(clock=lambda: now)
        app, created = _build_app(store, ttl_seconds=60)
        headers = {
            "Authorization": f"Bearer {_fake_jwt()}",
            IDEMPOTENCY_HEADER: "expiring-key-01",
        }
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await client.post("/reports", json=SAMPLE_BODY, headers=headers)
            now += 61.0
            after_ttl = await client.post("/reports", json=SAMPLE_BODY, headers=headers)

        assert first.json()["id"] != after_ttl.json()["id"]
        assert after_ttl.headers[REPLAYED_HEADER] == "false"
        assert len(created) == 2

    asyncio.run(_run())
