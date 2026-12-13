# DWMS Locations — PostGIS Schema & Seeding (Feature 21)

> **Objective 1 — Collect waste-location information**
> Branch: `feat/obj1/postgis` · Role: `IMP`

This module defines the PostgreSQL + PostGIS schema (`locations`), Alembic migrations, SQLAlchemy 2 + GeoAlchemy2 models, spatial query helpers, and idempotent seed data for the Location Reporting Service (`services/locations/`).

## Schema Overview

All tables live in the dedicated `locations` schema (SRID `4326`, WGS 84):

- **`locations.waste_locations`**: Georeferenced waste reports (`geometry(Point, 4326)`), amount bucket, fill percentage, waste type, road condition, source (`citizen`, `field_agent`, `iot_bin`), status (`active`, `stale`, `resolved`, `rejected`), multi-tenant `tenant_id`, optional `idempotency_key`, and `observed_at` for staleness TTL.
- **`locations.road_segments`**: Road accessibility segments (`geometry(LineString, 4326)`) with `road_condition` (`good`, `degraded`, `unpaved`, `impassable`).

Both spatial columns are indexed with **GiST** (`USING GIST (geom)`) to keep viewport and nearest-neighbour queries fast.

## Running Migrations & Seeding

```bash
# Set connection string (see root .env.example)
export LOCATIONS_DATABASE_URL="postgresql+psycopg://dwms:change-me-local-dev-only@localhost:5432/dwms"

# Apply PostGIS schema migration
alembic upgrade head

# Seed deterministic sample waste locations and road segments (idempotent)
python -m locations_db.seed
```

Standalone SQL scripts are also provided in `sql/001_init_postgis.sql` and `sql/002_seed_sample_data.sql`.
