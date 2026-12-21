import uuid

from httpx import AsyncClient
import pytest


@pytest.mark.asyncio
async def test_healthz_returns_ok_and_request_id(client: AsyncClient) -> None:
    resp = await client.get("/healthz", headers={"X-Request-ID": "trace-abc-123"})
    assert resp.status_code == 200
    assert resp.headers["X-Request-ID"] == "trace-abc-123"
    assert resp.json() == {"status": "ok", "postgis": "up", "redis": "up"}


@pytest.mark.asyncio
async def test_validation_error_uses_standard_error_envelope(
    client: AsyncClient, tenant_id: uuid.UUID
) -> None:
    # Invalid latitude (120.0 > 90.0) triggers RequestValidationError handler
    resp = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 120.0,
            "longitude": 11.5167,
            "amount_bucket": "HIGH",
            "waste_type": "PLASTIC",
            "reporter_id": "citizen-1",
            "observed_at": "2026-12-21T08:00:00Z",
        },
    )
    assert resp.status_code == 422
    body = resp.json()
    assert "error" in body
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "request_id" in body["error"]
    assert any("latitude" in err["field"] for err in body["error"]["details"])


@pytest.mark.asyncio
async def test_not_found_returns_standard_error_envelope(
    client: AsyncClient, tenant_id: uuid.UUID
) -> None:
    missing_id = uuid.uuid4()
    resp = await client.get(f"/api/v1/locations/{missing_id}", params={"tenant_id": str(tenant_id)})
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["error"]["path"] == f"/api/v1/locations/{missing_id}"