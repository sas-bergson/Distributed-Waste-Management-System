"""Deterministic sample seed data for the DWMS locations PostGIS schema."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from locations_db.enums import (
    AmountBucket,
    LocationSource,
    ReportStatus,
    RoadCondition,
    WasteType,
)

# Fixed reference timestamp so seed records remain deterministic across runs.
_SEED_REFERENCE_TIME = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)


@dataclass(frozen=True, slots=True)
class WasteLocationSeed:
    """Immutable seed specification for a waste_locations row."""

    id: str
    tenant_id: str
    source: LocationSource
    longitude: float
    latitude: float
    amount_bucket: AmountBucket
    fill_percentage: int | None
    waste_type: WasteType
    road_condition: RoadCondition
    status: ReportStatus
    observed_at: datetime
    bin_id: str | None = None
    notes: str | None = None


@dataclass(frozen=True, slots=True)
class RoadSegmentSeed:
    """Immutable seed specification for a road_segments row."""

    id: str
    tenant_id: str
    name: str
    coordinates: tuple[tuple[float, float], ...]
    road_condition: RoadCondition
    observed_at: datetime


WASTE_LOCATION_SEEDS: tuple[WasteLocationSeed, ...] = (
    WasteLocationSeed(
        id="11111111-1111-4111-8111-111111111101",
        tenant_id="default",
        source=LocationSource.IOT_BIN,
        bin_id="BIN-YDE-001",
        longitude=11.5167,
        latitude=3.8667,
        amount_bucket=AmountBucket.EMPTY,
        fill_percentage=5,
        waste_type=WasteType.MIXED,
        road_condition=RoadCondition.GOOD,
        status=ReportStatus.ACTIVE,
        observed_at=_SEED_REFERENCE_TIME - timedelta(hours=2),
        notes="Central collection bin recently cleared.",
    ),
    WasteLocationSeed(
        id="11111111-1111-4111-8111-111111111102",
        tenant_id="default",
        source=LocationSource.CITIZEN,
        longitude=11.5210,
        latitude=3.8712,
        amount_bucket=AmountBucket.LOW,
        fill_percentage=25,
        waste_type=WasteType.PLASTIC,
        road_condition=RoadCondition.GOOD,
        status=ReportStatus.ACTIVE,
        observed_at=_SEED_REFERENCE_TIME - timedelta(hours=6),
        notes="Plastic bottles accumulating near market entrance.",
    ),
    WasteLocationSeed(
        id="11111111-1111-4111-8111-111111111103",
        tenant_id="default",
        source=LocationSource.FIELD_AGENT,
        longitude=11.5085,
        latitude=3.8594,
        amount_bucket=AmountBucket.MODERATE,
        fill_percentage=55,
        waste_type=WasteType.ORGANIC,
        road_condition=RoadCondition.DEGRADED,
        status=ReportStatus.ACTIVE,
        observed_at=_SEED_REFERENCE_TIME - timedelta(days=1),
        notes="Organic market waste; potholes on approach road.",
    ),
    WasteLocationSeed(
        id="11111111-1111-4111-8111-111111111104",
        tenant_id="default",
        source=LocationSource.IOT_BIN,
        bin_id="BIN-YDE-004",
        longitude=11.5295,
        latitude=3.8801,
        amount_bucket=AmountBucket.HIGH,
        fill_percentage=82,
        waste_type=WasteType.MIXED,
        road_condition=RoadCondition.UNPAVED,
        status=ReportStatus.ACTIVE,
        observed_at=_SEED_REFERENCE_TIME - timedelta(hours=4),
        notes="High fill level reported by ultrasonic sensor.",
    ),
    WasteLocationSeed(
        id="11111111-1111-4111-8111-111111111105",
        tenant_id="default",
        source=LocationSource.FIELD_AGENT,
        longitude=11.4990,
        latitude=3.8520,
        amount_bucket=AmountBucket.OVERFLOW,
        fill_percentage=98,
        waste_type=WasteType.MIXED,
        road_condition=RoadCondition.IMPASSABLE,
        status=ReportStatus.ACTIVE,
        observed_at=_SEED_REFERENCE_TIME - timedelta(hours=1),
        notes="Overflowing skip; access road flooded after rain.",
    ),
    WasteLocationSeed(
        id="11111111-1111-4111-8111-111111111106",
        tenant_id="default",
        source=LocationSource.CITIZEN,
        longitude=11.5142,
        latitude=3.8475,
        amount_bucket=AmountBucket.UNKNOWN,
        fill_percentage=None,
        waste_type=WasteType.CONSTRUCTION,
        road_condition=RoadCondition.DEGRADED,
        status=ReportStatus.STALE,
        observed_at=_SEED_REFERENCE_TIME - timedelta(days=10),
        notes="Older than 7-day staleness TTL; kept for stale rendering tests.",
    ),
)

ROAD_SEGMENT_SEEDS: tuple[RoadSegmentSeed, ...] = (
    RoadSegmentSeed(
        id="22222222-2222-4222-8222-222222222201",
        tenant_id="default",
        name="Avenue Kennedy",
        coordinates=((11.5140, 3.8640), (11.5190, 3.8685)),
        road_condition=RoadCondition.GOOD,
        observed_at=_SEED_REFERENCE_TIME - timedelta(days=1),
    ),
    RoadSegmentSeed(
        id="22222222-2222-4222-8222-222222222202",
        tenant_id="default",
        name="Rue Mfoundi",
        coordinates=((11.5060, 3.8580), (11.5110, 3.8610)),
        road_condition=RoadCondition.DEGRADED,
        observed_at=_SEED_REFERENCE_TIME - timedelta(days=1),
    ),
    RoadSegmentSeed(
        id="22222222-2222-4222-8222-222222222203",
        tenant_id="default",
        name="Piste Nkolbisson",
        coordinates=((11.5270, 3.8780), (11.5320, 3.8820)),
        road_condition=RoadCondition.UNPAVED,
        observed_at=_SEED_REFERENCE_TIME - timedelta(days=2),
    ),
    RoadSegmentSeed(
        id="22222222-2222-4222-8222-222222222204",
        tenant_id="default",
        name="Voie Etoudi Sud",
        coordinates=((11.4970, 3.8505), (11.5010, 3.8535)),
        road_condition=RoadCondition.IMPASSABLE,
        observed_at=_SEED_REFERENCE_TIME - timedelta(hours=12),
    ),
)
