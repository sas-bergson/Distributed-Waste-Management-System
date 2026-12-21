from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AmountBucket(StrEnum):
    EMPTY = "EMPTY"
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    OVERFLOW = "OVERFLOW"
    UNKNOWN = "UNKNOWN"


class LocationStatus(StrEnum):
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"
    MERGED = "MERGED"


class RoadCondition(StrEnum):
    GOOD = "GOOD"
    DEGRADED = "DEGRADED"
    UNPAVED = "UNPAVED"
    IMPASSABLE = "IMPASSABLE"


class RequestState(StrEnum):
    REQUESTED = "REQUESTED"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    COLLECTED = "COLLECTED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class RequestPriority(StrEnum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class WasteReportCreate(BaseModel):
    tenant_id: UUID
    client_report_id: UUID | None = None
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    accuracy_m: float | None = Field(default=None, ge=0.0)
    location_source: str = Field(default="GPS")
    amount_bucket: AmountBucket
    waste_type: str = Field(..., min_length=1)
    description: str | None = None
    photo_url: str | None = None
    reporter_id: str = Field(..., min_length=1)
    reporter_role: str = Field(default="CITIZEN")
    observed_at: datetime


class WasteReportOut(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    client_report_id: UUID | None
    latitude: float
    longitude: float
    accuracy_m: float | None
    location_source: str
    amount_bucket: str
    waste_type: str
    description: str | None
    photo_url: str | None
    status: str
    reporter_id: str
    reporter_role: str
    observed_at: datetime
    created_at: datetime
    discovered_new_location: bool = False


class LocationUpdate(BaseModel):
    display_name: str | None = None
    description: str | None = None
    status: LocationStatus | None = None


class LocationOut(BaseModel):
    id: UUID
    tenant_id: UUID
    latitude: float
    longitude: float
    display_name: str
    description: str | None
    status: str
    current_amount_bucket: str
    primary_waste_type: str | None
    is_stale: bool
    last_reported_at: datetime
    reporter_id: str
    reporter_role: str
    created_at: datetime
    updated_at: datetime


class RoadSegmentCreate(BaseModel):
    tenant_id: UUID
    coordinates: list[tuple[float, float]] = Field(..., min_length=2)  # [(lon, lat), ...]
    road_name: str | None = None
    condition: RoadCondition = RoadCondition.GOOD
    reported_by: str
    reporter_role: str = "FIELD_AGENT"


class RoadSegmentOut(BaseModel):
    id: UUID
    tenant_id: UUID
    geometry: dict[str, Any]
    road_name: str | None
    condition: str
    reported_by: str
    reporter_role: str
    last_reported_at: datetime


class ServiceRequestCreate(BaseModel):
    tenant_id: UUID
    location_id: UUID
    priority: RequestPriority = RequestPriority.NORMAL
    notes: str | None = None
    requested_by: str
    actor_role: str = "OPERATOR"
    idempotency_key: str = Field(..., min_length=1)
    sla_deadline: datetime | None = None


class ServiceRequestTransition(BaseModel):
    tenant_id: UUID
    to_state: RequestState
    expected_version: int = Field(..., ge=1)
    actor_id: str
    actor_role: str
    assigned_provider_id: UUID | None = None
    reason: str | None = None


class AuditLogOut(BaseModel):
    id: UUID
    from_state: str | None
    to_state: str
    actor_id: str
    actor_role: str
    reason: str | None
    created_at: datetime


class ServiceRequestOut(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    state: str
    priority: str
    notes: str | None
    rejection_reason: str | None
    requested_by: str
    assigned_provider_id: UUID | None
    idempotency_key: str
    sla_deadline: datetime | None
    created_at: datetime
    assigned_at: datetime | None
    started_at: datetime | None
    collected_at: datetime | None
    rejected_at: datetime | None
    cancelled_at: datetime | None
    version: int
    audit_logs: list[AuditLogOut] = []