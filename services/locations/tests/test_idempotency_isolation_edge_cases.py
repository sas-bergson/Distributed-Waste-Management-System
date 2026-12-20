"""Feature 20 (20/TEST) - isolation edge cases for Idempotency-Key.

Author: @Swanelle. Expected to fail until PR #334 (20/IMP) is merged:
it imports app.idempotency, which arrives with that PR.
"""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI, Response

from app.idempotency import (
    IDEMPOTENCY_HEADER,
    REPLAYED_HEADER,
    IdempotencyMiddleware,
    InMemoryIdempotencyStore,
)

BODY = {"latitude": 3.848, "longitude": 11.5021, "amount_bucket": "high", "waste_type": "household"}


def _jwt(tenant: str, sub: str) -> str:
    def enc(data: dict[str, str]) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")

    return f"{enc({'alg': 'RS256'})}.{enc({'tenant_id': tenant, 'sub': sub})}.sig"


def _app() -> tuple[FastAPI, list[str]]:
    created: list[str] = []
    app = FastAPI()
    app.add_middleware(IdempotencyMiddleware, store=InMemoryIdempotencyStore())

    def _create(response: Response) -> dict[str, str]:
        report_id = str(uuid4())
        created.append(report_id)
        response.headers["Location"] = f"/reports/{report_id}"
        return {"id": report_id}

    @app.post("/reports", status_code=201)
    async def create_report(body: dict[str, Any], response: Response) -> dict[str, str]:
        return _create(response)

    @app.post("/reports/drafts", status_code=201)
    async def create_draft(body: dict[str, Any], response: Response) -> dict[str, str]:
        return _create(response)

    return app, created


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def test_two_agents_of_the_same_district_do_not_share_responses() -> None:
    async def run() -> None:
        app, created = _app()
        agent_a = {"Authorization": f"Bearer {_jwt('yaounde-1', 'agent-a')}",
                   IDEMPOTENCY_HEADER: "same-key-001"}
        agent_b = {"Authorization": f"Bearer {_jwt('yaounde-1', 'agent-b')}",
                   IDEMPOTENCY_HEADER: "same-key-001"}
        async with _client(app) as client:
            r_a = await client.post("/reports", json=BODY, headers=agent_a)
            r_b = await client.post("/reports", json=BODY, headers=agent_b)
        assert r_a.status_code == r_b.status_code == 201
        assert r_b.headers[REPLAYED_HEADER] == "false"
        assert r_a.json()["id"] != r_b.json()["id"]
        assert len(created) == 2

    asyncio.run(run())


def test_same_key_on_another_path_is_a_different_operation() -> None:
    async def run() -> None:
        app, created = _app()
        headers = {"Authorization": f"Bearer {_jwt('yaounde-1', 'agent-a')}",
                   IDEMPOTENCY_HEADER: "same-key-002"}
        async with _client(app) as client:
            report = await client.post("/reports", json=BODY, headers=headers)
            draft = await client.post("/reports/drafts", json=BODY, headers=headers)
        assert draft.headers[REPLAYED_HEADER] == "false"
        assert report.json()["id"] != draft.json()["id"]
        assert len(created) == 2

    asyncio.run(run())


@pytest.mark.xfail(reason="Open question: requests without a JWT all share one scope")
def test_anonymous_callers_do_not_replay_each_others_response() -> None:
    async def run() -> None:
        app, created = _app()
        headers = {IDEMPOTENCY_HEADER: "same-key-003"}  # no Authorization header
        async with _client(app) as client:
            first = await client.post("/reports", json=BODY, headers=headers)
            second = await client.post("/reports", json=BODY, headers=headers)
        assert first.status_code == 201
        assert second.headers[REPLAYED_HEADER] == "false"
        assert len(created) == 2

    asyncio.run(run())
