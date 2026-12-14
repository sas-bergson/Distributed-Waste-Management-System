"""SQLAlchemy 2.0 + GeoAlchemy2 models for the DWMS locations schema."""

from __future__ import annotations

import uuid
from datetime import datetime

from geoalchemy2 import Geometry
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    Index,
    SmallInteger,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from locations_db.enums import (
    AmountBucket,
    LocationSource,
    ReportStatus,
    RoadCondition,
    WasteType,
)

LOCATIONS_SCHEMA = "locations"
SRID_WGS84 = 4326


def _enum_values(enum_cls: type) -> list[str]:
    return [member.value for member in enum_cls]


class Base(DeclarativeBase):
    """Declarative base for all locations-schema models."""


class WasteLocation(Base):
    """Georeferenced waste deposit or smart-bin telemetry point."""

    __tablename__ = "waste_locations"
    __table_args__ = (
        CheckConstraint(
            "fill_percentage IS NULL OR (fill_percentage >= 0 AND fill_percentage <= 100)",
            name="ck_waste_locations_fill_percentage_range",
        ),
        Index("idx_waste_locations_geom", "geom", postgresql_using="gist"),
        Index("idx_waste_locations_tenant_status", "tenant_id", "status"),
        Index("idx_waste_locations_observed_at", "observed_at"),
        Index(
            "idx_waste_locations_idempotency",
            "tenant_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        {"schema": LOCATIONS_SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    tenant_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        server_default=text("'default'"),
    )
    reporter_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    source: Mapped[LocationSource] = mapped_column(
        Enum(
            LocationSource,
            name="location_source",
            schema=LOCATIONS_SCHEMA,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    bin_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    geom: Mapped[object] = mapped_column(
        Geometry(geometry_type="POINT", srid=SRID_WGS84, spatial_index=False),
        nullable=False,
    )
    amount_bucket: Mapped[AmountBucket] = mapped_column(
        Enum(
            AmountBucket,
            name="amount_bucket",
            schema=LOCATIONS_SCHEMA,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    fill_percentage: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    waste_type: Mapped[WasteType] = mapped_column(
        Enum(
            WasteType,
            name="waste_type",
            schema=LOCATIONS_SCHEMA,
            values_callable=_enum_values,
        ),
        nullable=False,
        server_default=text("'mixed'"),
    )
    road_condition: Mapped[RoadCondition] = mapped_column(
        Enum(
            RoadCondition,
            name="road_condition",
            schema=LOCATIONS_SCHEMA,
            values_callable=_enum_values,
        ),
        nullable=False,
        server_default=text("'good'"),
    )
    status: Mapped[ReportStatus] = mapped_column(
        Enum(
            ReportStatus,
            name="report_status",
            schema=LOCATIONS_SCHEMA,
            values_callable=_enum_values,
        ),
        nullable=False,
        server_default=text("'active'"),
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class RoadSegment(Base):
    """Road segment geometry and accessibility condition for map rendering."""

    __tablename__ = "road_segments"
    __table_args__ = (
        Index("idx_road_segments_geom", "geom", postgresql_using="gist"),
        Index("idx_road_segments_tenant_condition", "tenant_id", "road_condition"),
        {"schema": LOCATIONS_SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    tenant_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        server_default=text("'default'"),
    )
    name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    geom: Mapped[object] = mapped_column(
        Geometry(geometry_type="LINESTRING", srid=SRID_WGS84, spatial_index=False),
        nullable=False,
    )
    road_condition: Mapped[RoadCondition] = mapped_column(
        Enum(
            RoadCondition,
            name="road_condition",
            schema=LOCATIONS_SCHEMA,
            values_callable=_enum_values,
        ),
        nullable=False,
        server_default=text("'good'"),
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
