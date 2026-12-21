from datetime import UTC, datetime
import uuid

from httpx import AsyncClient
import pytest


@pytest.mark.asyncio
async def test_spf_request_lifecycle_cas_and_location_reset(
    client: AsyncClient, tenant_id: uuid.UUID
) -> None:
    now = datetime.now(UTC).isoformat()

    # 1. Create an OVERFLOW waste location
    rep = await client.post(
        "/api/v1/waste-reports",
        json={
            "tenant_id": str(tenant_id),
            "latitude": 3.8650,
            "longitude": 11.5150,
            "amount_bucket": "OVERFLOW",
            "waste_type": "MIXED",
            "reporter_id": "agent-1",
            "observed_at": now,
        },
    )
    location_id = rep.json()["location_id"]

    # 2. Create SPF Request (idempotent)
    req_payload = {
        "tenant_id": str(tenant_id),
        "location_id": location_id,
        "priority": "HIGH",
        "notes": "Urgent market overflow",
        "requested_by": "operator-1",
        "idempotency_key": "req-idem-001",
    }
    created = await client.post("/api/v1/requests", json=req_payload)
    assert created.status_code == 201
    req_data = created.json()
    req_id = req_data["id"]
    assert req_data["state"] == "REQUESTED"
    assert req_data["version"] == 1
    assert len(req_data["audit_logs"]) == 1

    # Duplicate idempotency key returns identical request
    dup = await client.post("/api/v1/requests", json=req_payload)
    assert dup.json()["id"] == req_id

    # 3. Stale CAS version must fail with 409 Conflict
    stale_cas = await client.patch(
        f"/api/v1/requests/{req_id}/state",
        json={
            "tenant_id": str(tenant_id),
            "to_state": "ASSIGNED",
            "expected_version": 99,
            "actor_id": "dispatcher-1",
            "actor_role": "DISPATCHER",
            "assigned_provider_id": str(uuid.uuid4()),
        },
    )
    assert stale_cas.status_code == 409

    # 4. Valid lifecycle transitions: REQUESTED -> ASSIGNED -> IN_PROGRESS -> COLLECTED
    provider_id = str(uuid.uuid4())
    for step, (next_state, ver) in enumerate(
        [("ASSIGNED", 1), ("IN_PROGRESS", 2), ("COLLECTED", 3)], start=1
    ):
        tr = await client.patch(
            f"/api/v1/requests/{req_id}/state",
            json={
                "tenant_id": str(tenant_id),
                "to_state": next_state,
                "expected_version": ver,
                "actor_id": "spf-driver-1",
                "actor_role": "SPF_OPERATOR",
                "assigned_provider_id": provider_id if next_state == "ASSIGNED" else None,
            },
        )
        assert tr.status_code == 200
        assert tr.json()["state"] == next_state
        assert tr.json()["version"] == ver + 1

    # 5. Verify full audit trail (4 entries: REQUESTED, ASSIGNED, IN_PROGRESS, COLLECTED)
    final_req = await client.get(
        f"/api/v1/requests/{req_id}", params={"tenant_id": str(tenant_id)}
    )
    assert len(final_req.json()["audit_logs"]) == 4

    # 6. Verify waste location bucket reset to EMPTY upon COLLECTED
    loc_after = await client.get(
        f"/api/v1/locations/{location_id}", params={"tenant_id": str(tenant_id)}
    )
    assert loc_after.json()["current_amount_bucket"] == "EMPTY"


@pytest.mark.asyncio
async def test_multi_tenant_isolation_and_road_segments(
    client: AsyncClient, tenant_id: uuid.UUID, other_tenant_id: uuid.UUID
) -> None:
    # Create road segment in tenant A
    road_resp = await client.post(
        "/api/v1/road-segments",
        json={
            "tenant_id": str(tenant_id),
            "coordinates": [[11.515, 3.865], [11.518, 3.868]],
            "road_name": "Avenue Kennedy",
            "condition": "DEGRADED",
            "reported_by": "agent-1",
        },
    )
    assert road_resp.status_code == 201

    # Tenant B must see zero road segments
    tenant_b_roads = await client.get(
        "/api/v1/road-segments",
        params={"tenant_id": str(other_tenant_id), "bbox": "11.50,3.85,11.53,3.90"},
    )
    assert tenant_b_roads.status_code == 200
    assert tenant_b_roads.json()["features"] == []