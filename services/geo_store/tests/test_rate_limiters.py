from datetime import UTC, datetime
import uuid

from httpx import AsyncClient
import pytest

from app.config import settings


@pytest.mark.asyncio
async def test_daily_discovery_quota_blocks_third_new_location_but_allows_existing(
    client: AsyncClient, tenant_id: uuid.UUID
) -> None:
    now = datetime.now(UTC).isoformat()

    # Discovery #1 (allowed)
    r1 = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.8500,
            "longitude": 11.5000,
            "amount_bucket": "LOW",
            "waste_type": "PLASTIC",
            "reporter_id": "citizen-quota",
            "observed_at": now,
        },
    )
    assert r1.status_code == 201
    assert r1.json()["discovered_new_location"] is True
    assert r1.headers["X-Discovery-Remaining"] == "1"

    # Discovery #2 (> 8m away from #1 -> allowed, exhausts daily quota of 2)
    r2 = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.8600,
            "longitude": 11.5100,
            "amount_bucket": "MODERATE",
            "waste_type": "ORGANIC",
            "reporter_id": "citizen-quota",
            "observed_at": now,
        },
    )
    assert r2.status_code == 201
    assert r2.json()["discovered_new_location"] is True
    assert r2.headers["X-Discovery-Remaining"] == "0"

    # Discovery #3 (brand-new coordinates -> rejected with 429)
    r3 = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.8700,
            "longitude": 11.5200,
            "amount_bucket": "HIGH",
            "waste_type": "MIXED",
            "reporter_id": "citizen-quota",
            "observed_at": now,
        },
    )
    assert r3.status_code == 429
    assert r3.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    assert "Retry-After" in r3.headers

    # Submitting to an ALREADY registered location (#1) still succeeds!
    r4 = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.85001,
            "longitude": 11.50001,
            "amount_bucket": "HIGH",
            "waste_type": "PLASTIC",
            "reporter_id": "citizen-quota",
            "observed_at": now,
        },
    )
    assert r4.status_code == 201
    assert r4.json()["discovered_new_location"] is False


@pytest.mark.asyncio
async def test_sliding_window_report_rate_limit(
    client: AsyncClient, tenant_id: uuid.UUID, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_reports_max", 3)
    now = datetime.now(UTC).isoformat()

    # Seed one location via an exempt ADMIN so subsequent citizen reports attach to it
    await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.8900,
            "longitude": 11.5300,
            "amount_bucket": "LOW",
            "waste_type": "MIXED",
            "reporter_id": "admin-seed",
            "reporter_role": "ADMIN",
            "observed_at": now,
        },
    )

    for i in range(3):
        res = await client.post(
            "/api/v1/waste-reports",
            json={
                "tenant_id": str(tenant_id),
                "latitude": 3.8900,
                "longitude": 11.5300,
                "amount_bucket": "MODERATE",
                "waste_type": "MIXED",
                "reporter_id": "spammer-1",
                "observed_at": now,
            },
        )
        assert res.status_code == 201, f"Request {i + 1} failed unexpectedly"

    # 4th request within window must return 429
    blocked = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.8900,
            "longitude": 11.5300,
            "amount_bucket": "HIGH",
            "waste_type": "MIXED",
            "reporter_id": "spammer-1",
            "observed_at": now,
        },
    )
    assert blocked.status_code == 429