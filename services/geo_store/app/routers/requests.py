from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
import redis.asyncio as redis
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import RequestAuditLog, ServiceRequest
from app.redis_client import get_redis, invalidate_tenant_geo_cache
from app.schemas import (
    AuditLogOut,
    RequestState,
    ServiceRequestCreate,
    ServiceRequestOut,
    ServiceRequestTransition,
)

router = APIRouter(prefix="/api/v1/requests", tags=["SPF Requests"])

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "REQUESTED": {"ASSIGNED", "REJECTED", "CANCELLED"},
    "ASSIGNED": {"IN_PROGRESS", "REJECTED", "CANCELLED"},
    "IN_PROGRESS": {"COLLECTED", "REJECTED", "CANCELLED"},
    "COLLECTED": set(),
    "REJECTED": set(),
    "CANCELLED": set(),
}


def _to_out(req: ServiceRequest) -> ServiceRequestOut:
    return ServiceRequestOut(
        id=req.id,
        tenant_id=req.tenant_id,
        location_id=req.location_id,
        state=req.state,
        priority=req.priority,
        notes=req.notes,
        rejection_reason=req.rejection_reason,
        requested_by=req.requested_by,
        assigned_provider_id=req.assigned_provider_id,
        idempotency_key=req.idempotency_key,
        sla_deadline=req.sla_deadline,
        created_at=req.created_at,
        assigned_at=req.assigned_at,
        started_at=req.started_at,
        collected_at=req.collected_at,
        rejected_at=req.rejected_at,
        cancelled_at=req.cancelled_at,
        version=req.version,
        audit_logs=[
            AuditLogOut(
                id=log.id,
                from_state=log.from_state,
                to_state=log.to_state,
                actor_id=log.actor_id,
                actor_role=log.actor_role,
                reason=log.reason,
                created_at=log.created_at,
            )
            for log in req.audit_logs
        ],
    )


@router.post("", response_model=ServiceRequestOut, status_code=status.HTTP_201_CREATED)
async def create_service_request(
    payload: ServiceRequestCreate,
    db: AsyncSession = Depends(get_db),
) -> ServiceRequestOut:
    stmt = (
        select(ServiceRequest)
        .options(selectinload(ServiceRequest.audit_logs))
        .where(
            ServiceRequest.tenant_id == payload.tenant_id,
            ServiceRequest.idempotency_key == payload.idempotency_key,
        )
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        return _to_out(existing)

    req = ServiceRequest(
        tenant_id=payload.tenant_id,
        location_id=payload.location_id,
        state=RequestState.REQUESTED.value,
        priority=payload.priority.value,
        notes=payload.notes,
        requested_by=payload.requested_by,
        idempotency_key=payload.idempotency_key,
        sla_deadline=payload.sla_deadline,
    )
    db.add(req)
    await db.flush()

    audit = RequestAuditLog(
        request_id=req.id,
        tenant_id=payload.tenant_id,
        from_state=None,
        to_state=RequestState.REQUESTED.value,
        actor_id=payload.requested_by,
        actor_role=payload.actor_role,
        reason=payload.notes,
    )
    db.add(audit)
    await db.commit()

    refreshed = (
        await db.execute(
            select(ServiceRequest)
            .options(selectinload(ServiceRequest.audit_logs))
            .where(ServiceRequest.id == req.id)
        )
    ).scalar_one()
    return _to_out(refreshed)


@router.get("", response_model=list[ServiceRequestOut])
async def list_service_requests(
    tenant_id: UUID,
    state: RequestState | None = None,
    location_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> list[ServiceRequestOut]:
    stmt = (
        select(ServiceRequest)
        .options(selectinload(ServiceRequest.audit_logs))
        .where(ServiceRequest.tenant_id == tenant_id)
        .order_by(ServiceRequest.created_at.desc())
        .limit(limit)
    )
    if state:
        stmt = stmt.where(ServiceRequest.state == state.value)
    if location_id:
        stmt = stmt.where(ServiceRequest.location_id == location_id)

    rows = (await db.execute(stmt)).scalars().all()
    return [_to_out(r) for r in rows]


@router.get("/{request_id}", response_model=ServiceRequestOut)
async def get_service_request(
    request_id: UUID,
    tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ServiceRequestOut:
    stmt = (
        select(ServiceRequest)
        .options(selectinload(ServiceRequest.audit_logs))
        .where(ServiceRequest.id == request_id, ServiceRequest.tenant_id == tenant_id)
    )
    req = (await db.execute(stmt)).scalar_one_or_none()
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")
    return _to_out(req)


@router.patch("/{request_id}/state", response_model=ServiceRequestOut)
async def transition_request_state(
    request_id: UUID,
    payload: ServiceRequestTransition,
    db: AsyncSession = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> ServiceRequestOut:
    stmt = (
        select(ServiceRequest)
        .options(selectinload(ServiceRequest.audit_logs))
        .where(ServiceRequest.id == request_id, ServiceRequest.tenant_id == payload.tenant_id)
    )
    req = (await db.execute(stmt)).scalar_one_or_none()
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")

    if req.version != payload.expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Version mismatch: expected {payload.expected_version}, current is {req.version}",
        )

    target = payload.to_state.value
    if target not in ALLOWED_TRANSITIONS.get(req.state, set()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid state transition from {req.state} to {target}",
        )

    now = datetime.now(UTC)
    prev_state = req.state
    req.state = target
    req.version += 1

    if target == "ASSIGNED":
        req.assigned_provider_id = payload.assigned_provider_id
        req.assigned_at = now
    elif target == "IN_PROGRESS":
        req.started_at = now
    elif target == "COLLECTED":
        req.collected_at = now
        # Reset waste location bucket to EMPTY per Scenario 3 in README.md
        await db.execute(
            text("""
                UPDATE locations.locations
                SET current_amount_bucket = 'EMPTY',
                    last_reported_at = :now,
                    updated_at = :now
                WHERE id = :location_id AND tenant_id = :tenant_id
            """),
            {"now": now, "location_id": str(req.location_id), "tenant_id": str(req.tenant_id)},
        )
        await invalidate_tenant_geo_cache(r, str(req.tenant_id))
    elif target == "REJECTED":
        req.rejected_at = now
        req.rejection_reason = payload.reason
    elif target == "CANCELLED":
        req.cancelled_at = now
        req.rejection_reason = payload.reason

    db.add(
        RequestAuditLog(
            request_id=req.id,
            tenant_id=req.tenant_id,
            from_state=prev_state,
            to_state=target,
            actor_id=payload.actor_id,
            actor_role=payload.actor_role,
            reason=payload.reason,
        )
    )
    await db.commit()
    return await get_service_request(request_id=request_id, tenant_id=payload.tenant_id, db=db)