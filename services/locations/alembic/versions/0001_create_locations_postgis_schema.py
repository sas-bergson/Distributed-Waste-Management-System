"""Create PostGIS locations schema, tables, enums, and GiST spatial indexes.

Revision ID: 0001_locations_postgis
Revises:
Create Date: 2026-12-13 00:00:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_locations_postgis"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "locations"


def upgrade() -> None:
    """Create PostGIS extension, locations schema, enum types, tables, and indexes."""
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")

    amount_bucket_enum = postgresql.ENUM(
        "empty",
        "low",
        "moderate",
        "high",
        "overflow",
        "unknown",
        name="amount_bucket",
        schema=SCHEMA,
        create_type=True,
    )
    road_condition_enum = postgresql.ENUM(
        "good",
        "degraded",
        "unpaved",
        "impassable",
        name="road_condition",
        schema=SCHEMA,
        create_type=True,
    )
    waste_type_enum = postgresql.ENUM(
        "organic",
        "plastic",
        "metal",
        "glass",
        "mixed",
        "hazardous",
        "construction",
        "electronic",
        "other",
        name="waste_type",
        schema=SCHEMA,
        create_type=True,
    )
    location_source_enum = postgresql.ENUM(
        "citizen",
        "field_agent",
        "iot_bin",
        name="location_source",
        schema=SCHEMA,
        create_type=True,
    )
    report_status_enum = postgresql.ENUM(
        "active",
        "stale",
        "resolved",
        "rejected",
        name="report_status",
        schema=SCHEMA,
        create_type=True,
    )

    op.create_table(
        "waste_locations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "tenant_id",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("'default'"),
        ),
        sa.Column("reporter_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source", location_source_enum, nullable=False),
        sa.Column("bin_id", sa.String(length=64), nullable=True),
        sa.Column(
            "geom",
            geoalchemy2.Geometry(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("amount_bucket", amount_bucket_enum, nullable=False),
        sa.Column("fill_percentage", sa.SmallInteger(), nullable=True),
        sa.Column(
            "waste_type",
            waste_type_enum,
            nullable=False,
            server_default=sa.text("'mixed'"),
        ),
        sa.Column(
            "road_condition",
            road_condition_enum,
            nullable=False,
            server_default=sa.text("'good'"),
        ),
        sa.Column(
            "status",
            report_status_enum,
            nullable=False,
            server_default=sa.text("'active'"),
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("photo_url", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column(
            "observed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "fill_percentage IS NULL OR (fill_percentage >= 0 AND fill_percentage <= 100)",
            name="ck_waste_locations_fill_percentage_range",
        ),
        schema=SCHEMA,
    )

    op.create_index(
        "idx_waste_locations_geom",
        "waste_locations",
        ["geom"],
        schema=SCHEMA,
        postgresql_using="gist",
    )
    op.create_index(
        "idx_waste_locations_tenant_status",
        "waste_locations",
        ["tenant_id", "status"],
        schema=SCHEMA,
    )
    op.create_index(
        "idx_waste_locations_observed_at",
        "waste_locations",
        ["observed_at"],
        schema=SCHEMA,
    )
    op.create_index(
        "idx_waste_locations_idempotency",
        "waste_locations",
        ["tenant_id", "idempotency_key"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )

    op.create_table(
        "road_segments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "tenant_id",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("'default'"),
        ),
        sa.Column("name", sa.String(length=160), nullable=True),
        sa.Column(
            "geom",
            geoalchemy2.Geometry(geometry_type="LINESTRING", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column(
            "road_condition",
            road_condition_enum,
            nullable=False,
            server_default=sa.text("'good'"),
        ),
        sa.Column(
            "observed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema=SCHEMA,
    )

    op.create_index(
        "idx_road_segments_geom",
        "road_segments",
        ["geom"],
        schema=SCHEMA,
        postgresql_using="gist",
    )
    op.create_index(
        "idx_road_segments_tenant_condition",
        "road_segments",
        ["tenant_id", "road_condition"],
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Drop road_segments, waste_locations, indexes, and enum types."""
    op.drop_index("idx_road_segments_tenant_condition", table_name="road_segments", schema=SCHEMA)
    op.drop_index("idx_road_segments_geom", table_name="road_segments", schema=SCHEMA)
    op.drop_table("road_segments", schema=SCHEMA)

    op.drop_index("idx_waste_locations_idempotency", table_name="waste_locations", schema=SCHEMA)
    op.drop_index("idx_waste_locations_observed_at", table_name="waste_locations", schema=SCHEMA)
    op.drop_index("idx_waste_locations_tenant_status", table_name="waste_locations", schema=SCHEMA)
    op.drop_index("idx_waste_locations_geom", table_name="waste_locations", schema=SCHEMA)
    op.drop_table("waste_locations", schema=SCHEMA)

    for enum_name in (
        "report_status",
        "location_source",
        "waste_type",
        "road_condition",
        "amount_bucket",
    ):
        op.execute(f"DROP TYPE IF EXISTS {SCHEMA}.{enum_name}")
