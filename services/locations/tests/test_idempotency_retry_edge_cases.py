"""Feature 20 (20/TEST) - retry and validation edge cases for Idempotency-Key.

Author: @Marie-mk. Expected to fail until PR #334 (20/IMP) is merged:
it imports app.idempotency, which arrives with that PR.
"""

from __future__ import annotations

import asyncio
import base64
import json
from uuid import uuid4

import httpx
from fastapi import FastAPI, Response
from pydantic import BaseModel, Field

from app.idempotency import (
    IDEMPOTENCY_HEADER,
    REPLAYED_HEADER,
    IdempotencyMiddleware,
    InMemoryIdempotencyStore,
)

BODY = {"latitude": 3.848, "longitude": 11.5021, "amount_bucket": "high", "waste_type": "household"}


class Report(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    amount_bucket: str
    waste_type: str


def _jwt() -> str:
    def enc(data: dict[str, str]) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")

    return f"{enc({'alg': 'RS256'})}.{enc({'tenant_id': 'yaounde-1', 'sub': 'agent-01'})}.sig"


def _app() -> tuple[FastAPI, list[str]]:
    created: list[str] = []
    app = FastAPI()
    app.add_middleware(IdempotencyMiddleware, store=InMemoryIdempotencyStore())

    @app.post("/reports", status_code=201)
    async def create_report(body: Report, response: Response) -> dict[str, str]:
        report_id = str(uuid4())
        created.append(report_id)
        response.headers["Location"] = f"/reports/{report_id}"
        return {"id": report_id}

    @app.get("/reports/{report_id}")
    async def read_report(report_id: str) -> dict[str, str]:
        return {"id": report_id}

    return app, created


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _headers(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {_jwt()}", IDEMPOTENCY_HEADER: key}


def test_key_of_exactly_255_characters_is_accepted() -> None:
    async def run() -> None:
        app, created = _app()
        async with _client(app) as client:
            resp = await client.post("/reports", json=BODY, headers=_headers("k" * 255))
        assert resp.status_code == 201
        assert len(created) == 1

    asyncio.run(run())


def test_five_retries_create_a_single_report() -> None:
    async def run() -> None:
        app, created = _app()
        async with _client(app) as client:
            responses = [
                await client.post("/reports", json=BODY, headers=_headers("retry-key-5x"))
                for _ in range(5)
            ]
        assert {r.status_code for r in responses} == {201}
        assert {r.json()["id"] for r in responses} == {responses[0].json()["id"]}
        assert [r.headers[REPLAYED_HEADER] for r in responses] == ["false"] + ["true"] * 4
        assert len(created) == 1

    asyncio.run(run())


def test_rejected_body_is_not_remembered_so_corrected_retry_succeeds() -> None:
    async def run() -> None:
        app, created = _app()
        bad_body = {**BODY, "latitude": 200}  # impossible latitude
        async with _client(app) as client:
            rejected = await client.post("/reports", json=bad_body, headers=_headers("fix-key"))
            fixed = await client.post("/reports", json=BODY, headers=_headers("fix-key"))
        assert rejected.status_code == 422
        assert fixed.status_code == 201
        assert fixed.headers[REPLAYED_HEADER] == "false"
        assert len(created) == 1

    asyncio.run(run())


def test_get_requests_are_not_intercepted() -> None:
    async def run() -> None:
        app, _ = _app()
        async with _client(app) as client:
            resp = await client.get("/reports/abc", headers=_headers("get-key"))
        assert resp.status_code == 200
        assert REPLAYED_HEADER not in resp.headers

    asyncio.run(run())
