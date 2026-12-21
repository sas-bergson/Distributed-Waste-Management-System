from datetime import UTC, datetime, timedelta
import uuid

from httpx import AsyncClient
import pytest


@pytest.mark.asyncio
async def test_progressive_discovery_and_8m_proximity_clustering(
    client: AsyncClient, tenant_id: uuid.UUID
) -> None:
    now = datetime.now(UTC).isoformat()

    # 1. First report at brand-new coordinates -> discovers a new location
    r1 = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.866700,
            "longitude": 11.516700,
            "amount_bucket": "MODERATE",
            "waste_type": "ORGANIC",
            "description": "Market Corner",
            "reporter_id": "user-1",
            "observed_at": now,
        },
    )
    assert r1.status_code == 201
    data1 = r1.json()
    assert data1["discovered_new_location"] is True
    discovered_loc_id = data1["location_id"]

    # 2. Second report ~3 meters away (< 8m threshold) -> attaches to SAME location & updates bucket
    r2 = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.866725,
            "longitude": 11.516710,
            "amount_bucket": "OVERFLOW",
            "waste_type": "PLASTIC",
            "reporter_id": "user-2",
            "observed_at": now,
        },
    )
    assert r2.status_code == 201
    data2 = r2.json()
    assert data2["discovered_new_location"] is False
    assert data2["location_id"] == discovered_loc_id

    # 3. Verify denormalized state on the parent location updated to OVERFLOW / PLASTIC
    loc_resp = await client.get(
        f"/api/v1/locations/{discovered_loc_id}", params={"tenant_id": str(tenant_id)}
    )
    assert loc_resp.status_code == 200
    loc = loc_resp.json()
    assert loc["current_amount_bucket"] == "OVERFLOW"
    assert loc["primary_waste_type"] == "PLASTIC"
    assert loc["is_stale"] is False


@pytest.mark.asyncio
async def test_offline_sync_client_report_id_is_idempotent(
    client: AsyncClient, tenant_id: uuid.UUID
) -> None:
    client_rep_id = str(uuid.uuid4())
    payload = {
        "tenant_id": str(tenant_id),
        "client_report_id": client_rep_id,
        "latitude": 3.8700,
        "longitude": 11.5200,
        "amount_bucket": "HIGH",
        "waste_type": "MIXED",
        "reporter_id": "agent-offline",
        "observed_at": datetime.now(UTC).isoformat(),
    }

    first = await client.post("/api/v1/waste-reports", json=payload)
    second = await client.post("/api/v1/waste-reports", json=payload)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["location_id"] == second.json()["location_id"]


@pytest.mark.asyncio
async def test_viewport_bbox_and_7_day_staleness_rule(
    client: AsyncClient, tenant_id: uuid.UUID
) -> None:
    stale_time = (datetime.now(UTC) - timedelta(days=9)).isoformat()

    # Submit a report observed 9 days ago (> 7-day staleness threshold)
    rep = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.8800,
            "longitude": 11.5100,
            "amount_bucket": "HIGH",
            "waste_type": "MIXED",
            "reporter_id": "user-stale",
            "observed_at": stale_time,
        },
    )
    assert rep.status_code == 201

    # Query bounding box covering Yaoundé
    fc_resp = await client.get(
        "/api/v1/locations",
        params={"tenant_id": str(tenant_id), "bbox": "11.50,3.85,11.53,3.90"},
    )
    assert fc_resp.status_code == 200
    fc = fc_resp.json()
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == 1

    props = fc["features"][0]["properties"]
    assert props["is_stale"] is True
    assert props["raw_amount_bucket"] == "HIGH"
    # Map rendering rule: stale locations degrade to UNKNOWN (greyed out on map)
    assert props["current_amount_bucket"] == "UNKNOWN"