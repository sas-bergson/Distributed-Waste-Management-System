"""Idempotent database seeder for the DWMS locations PostGIS schema."""

from __future__ import annotations

import os
import uuid

from geoalchemy2.elements import WKTElement
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from locations_db.models import RoadSegment, SRID_WGS84, WasteLocation
from locations_db.seed_data import ROAD_SEGMENT_SEEDS, WASTE_LOCATION_SEEDS


def _sync_database_url(raw_url: str) -> str:
    return raw_url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)


def seed_locations(session: Session) -> tuple[int, int]:
    """Insert deterministic sample waste locations and road segments idempotently.

    Returns a tuple of ``(waste_locations_inserted, road_segments_inserted)``.
    """
    waste_inserted = 0
    for item in WASTE_LOCATION_SEEDS:
        stmt = (
            pg_insert(WasteLocation)
            .values(
                id=uuid.UUID(item.id),
                tenant_id=item.tenant_id,
                source=item.source,
                bin_id=item.bin_id,
                geom=WKTElement(f"POINT({item.longitude} {item.latitude})", srid=SRID_WGS84),
                amount_bucket=item.amount_bucket,
                fill_percentage=item.fill_percentage,
                waste_type=item.waste_type,
                road_condition=item.road_condition,
                status=item.status,
                notes=item.notes,
                observed_at=item.observed_at,
            )
            .on_conflict_do_nothing(index_elements=["id"])
        )
        result = session.execute(stmt)
        waste_inserted += result.rowcount or 0

    road_inserted = 0
    for segment in ROAD_SEGMENT_SEEDS:
        coord_wkt = ", ".join(f"{lon} {lat}" for lon, lat in segment.coordinates)
        stmt = (
            pg_insert(RoadSegment)
            .values(
                id=uuid.UUID(segment.id),
                tenant_id=segment.tenant_id,
                name=segment.name,
                geom=WKTElement(f"LINESTRING({coord_wkt})", srid=SRID_WGS84),
                road_condition=segment.road_condition,
                observed_at=segment.observed_at,
            )
            .on_conflict_do_nothing(index_elements=["id"])
        )
        result = session.execute(stmt)
        road_inserted += result.rowcount or 0

    session.commit()
    return waste_inserted, road_inserted


def main() -> None:
    """CLI entrypoint for seeding the locations database."""
    raw_url = os.environ.get("LOCATIONS_DATABASE_URL")
    if not raw_url:
        raise SystemExit("LOCATIONS_DATABASE_URL environment variable is required.")

    engine = create_engine(_sync_database_url(raw_url), future=True)
    with Session(engine) as session:
        waste_count, road_count = seed_locations(session)
    print(
        f"Seeded {waste_count} waste_locations and {road_count} road_segments "
        "(existing rows skipped)."
    )


if __name__ == "__main__":
    main()
