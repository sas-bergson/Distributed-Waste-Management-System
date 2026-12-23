"""Idempotent seeding script for local development and demo scenarios."""

import asyncio
from datetime import UTC, datetime, timedelta
import uuid

from sqlalchemy import text

from app.database import AsyncSessionLocal

DEFAULT_TENANT_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        count = (
            await db.execute(
                text("SELECT COUNT(*) FROM locations.locations WHERE tenant_id = :tid"),
                {"tid": str(DEFAULT_TENANT_ID)},
            )
        ).scalar_one()
        if count > 0:
            print(f"Seed skipped: {count} locations already exist for tenant {DEFAULT_TENANT_ID}.")
            return

        now = datetime.now(UTC)
        # Seed waste reports around Yaoundé (triggers will auto-discover 4 distinct locations)
        sample_reports = [
            (3.8667, 11.5167, "OVERFLOW", "MIXED", "Marché Central North Gate", now - timedelta(hours=1)),
            (3.86672, 11.51671, "OVERFLOW", "MIXED", "Duplicate proximity report (<8m)", now),
            (3.8721, 11.5214, "HIGH", "PLASTIC", "Carrefour Bastos Collection Point", now - timedelta(hours=3)),
            (3.8580, 11.5020, "MODERATE", "ORGANIC", "Melen Polytechnic Junction", now - timedelta(days=1)),
            (3.8810, 11.5105, "LOW", "CONSTRUCTION", "Nlongkak Roundabout", now - timedelta(days=10)),  # Stale >7d
        ]

        for idx, (lat, lon, bucket, wtype, desc, obs) in enumerate(sample_reports):
            await db.execute(
                text("""
                    INSERT INTO locations.waste_reports (
                        tenant_id, client_report_id, location, accuracy_m, location_source,
                        amount_bucket, waste_type, description, reporter_id, reporter_role, observed_at
                    ) VALUES (
                        :tid, :cid, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326),
                        4.5, 'GPS', :bucket, :wtype, :desc, :rep, 'FIELD_AGENT', :obs
                    )
                """),
                {
                    "tid": str(DEFAULT_TENANT_ID),
                    "cid": str(uuid.uuid5(DEFAULT_TENANT_ID, f"seed-report-{idx}")),
                    "lon": lon,
                    "lat": lat,
                    "bucket": bucket,
                    "wtype": wtype,
                    "desc": desc,
                    "rep": "seed-agent-01",
                    "obs": obs,
                },
            )

        # Seed serving road segments (Dimension B)
        roads = [
            ("Avenue Kennedy", "GOOD", "LINESTRING(11.5150 3.8655, 11.5180 3.8680)"),
            ("Rue de Melen", "DEGRADED", "LINESTRING(11.5005 3.8570, 11.5040 3.8595)"),
            ("Piste Nlongkak", "IMPASSABLE", "LINESTRING(11.5095 3.8800, 11.5120 3.8820)"),
        ]
        for name, cond, wkt in roads:
            await db.execute(
                text("""
                    INSERT INTO locations.road_segments (
                        tenant_id, geometry, road_name, condition, reported_by, reporter_role
                    ) VALUES (
                        :tid, ST_SetSRID(ST_GeomFromText(:wkt), 4326), :name, :cond, 'seed-agent-01', 'FIELD_AGENT'
                    )
                """),
                {"tid": str(DEFAULT_TENANT_ID), "wkt": wkt, "name": name, "cond": cond},
            )

        await db.commit()
        print("Database seeded successfully with 4 discovered locations, 5 reports, and 3 road segments.")


if __name__ == "__main__":
    asyncio.run(seed())