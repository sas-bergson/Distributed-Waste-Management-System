# PostGIS schema and seeding (Feature 21)

**Service:** `services/locations` · **Owner (IMP):** Sandra Colleh Kayeh (@SCK2005) · **Status:** code exists only on her fork, branch `feat/obj1/postgis` at commit `1921eb6`; not merged yet (PR #331)

## Purpose

Feature 21 owns the PostgreSQL + PostGIS storage for waste locations and road
segments. It creates the `locations` schema, the two tables, the enum types, the
GiST spatial indexes, one Alembic migration, and a deterministic seed.

The code lives on @SCK2005's fork only, at commit `1921eb6` of her branch
`feat/obj1/postgis`. It is not merged yet (see PR #331, which replaces the
earlier PR #319). This page is new documentation.

## Where it fits

```mermaid
flowchart LR
  R["Report API<br/>Feature 18"] --> W[(locations.waste_locations)]
  M["MQTT ingestion<br/>Feature 22"] --> W
  I["Idempotency middleware<br/>Feature 20"] --> R
  S["Signed-in reporters<br/>citizen, field agent, bin"] --> I
  W --> G{{"PostGIS<br/>srid 4326"}}
  D[(locations.road_segments)] --> G
  G --> Q["Spatial queries<br/>bbox, radius"]
```

The catalogue (`SUB_MODULES.md`, Group 4) gives this feature the container `DB`,
so Feature 21 is a schema, not a network service. It answers no HTTP request and
publishes no OpenAPI file. Other features write rows and run spatial queries
through their own database connection.

## Data model

All objects live in the schema `locations`. One rule applies to every geometry
column: the coordinate reference system is SRID 4326 (WGS 84), and the coordinate
order is **longitude, latitude**, the PostGIS order. A caller that passes
latitude first writes a point in the wrong place.

### `locations.waste_locations`

One row is one waste report or one bin reading.

| Column | Type | Null | Default | Meaning |
|---|---|---|---|---|
| `id` | `uuid` | no | `gen_random_uuid()` | Primary key |
| `tenant_id` | `varchar(64)` | no | `'default'` | Tenant that owns the row |
| `reporter_id` | `uuid` | yes | none | Reporter or user that sent the report |
| `source` | `locations.location_source` | no | none | `citizen`, `field_agent`, or `iot_bin` |
| `bin_id` | `varchar(64)` | yes | none | Sensor or bin identifier, for telemetry rows |
| `geom` | `geometry(Point, 4326)` | no | none | Location of the deposit |
| `amount_bucket` | `locations.amount_bucket` | no | none | How full the deposit is |
| `fill_percentage` | `smallint` | yes | none | Measured fill level, 0–100 |
| `waste_type` | `locations.waste_type` | no | `'mixed'` | Waste stream |
| `road_condition` | `locations.road_condition` | no | `'good'` | Access condition at the point |
| `status` | `locations.report_status` | no | `'active'` | Lifecycle state of the report |
| `notes` | `text` | yes | none | Free text from the reporter |
| `photo_url` | `text` | yes | none | Link to an attached photo (Feature 19) |
| `idempotency_key` | `varchar(255)` | yes | none | Client key that stops a double insert |
| `observed_at` | `timestamptz` | no | `now()` | When the deposit was seen; staleness uses this |
| `created_at` | `timestamptz` | no | `now()` | Insert time |
| `updated_at` | `timestamptz` | no | `now()` | Last write time |

One check constraint guards the percentage:

```
ck_waste_locations_fill_percentage_range:
fill_percentage IS NULL OR (fill_percentage >= 0 AND fill_percentage <= 100)
```

### `locations.road_segments`

One row is one road segment with its access condition.

| Column | Type | Null | Default | Meaning |
|---|---|---|---|---|
| `id` | `uuid` | no | `gen_random_uuid()` | Primary key |
| `tenant_id` | `varchar(64)` | no | `'default'` | Tenant that owns the row |
| `name` | `varchar(160)` | yes | none | Street name, for the legend and tooltips |
| `geom` | `geometry(LineString, 4326)` | no | none | Segment geometry |
| `road_condition` | `locations.road_condition` | no | `'good'` | `good`, `degraded`, `unpaved`, `impassable` |
| `observed_at` | `timestamptz` | no | `now()` | When the condition was seen |
| `created_at` | `timestamptz` | no | `now()` | Insert time |
| `updated_at` | `timestamptz` | no | `now()` | Last write time |

### Enum types

| Type | Values |
|---|---|
| `locations.amount_bucket` | `empty`, `low`, `moderate`, `high`, `overflow`, `unknown` |
| `locations.road_condition` | `good`, `degraded`, `unpaved`, `impassable` |
| `locations.waste_type` | `organic`, `plastic`, `metal`, `glass`, `mixed`, `hazardous`, `construction`, `electronic`, `other` |
| `locations.location_source` | `citizen`, `field_agent`, `iot_bin` |
| `locations.report_status` | `active`, `stale`, `resolved`, `rejected` |

The six amount buckets and the four road conditions are the same identifiers the
palette uses (Feature 25). The schema stores the identifier; it does not store a
colour.

### Indexes

| Index | Table | Definition | Purpose |
|---|---|---|---|
| `idx_waste_locations_geom` | `waste_locations` | GiST on `geom` | Bounding-box search |
| `idx_waste_locations_tenant_status` | `waste_locations` | btree on `(tenant_id, status)` | Tenant listing by state |
| `idx_waste_locations_observed_at` | `waste_locations` | btree on `observed_at` | Staleness sweep by age |
| `idx_waste_locations_idempotency` | `waste_locations` | unique btree on `(tenant_id, idempotency_key)` where `idempotency_key IS NOT NULL` | One row per client key per tenant |
| `idx_road_segments_geom` | `road_segments` | GiST on `geom` | Bounding-box search on roads |
| `idx_road_segments_tenant_condition` | `road_segments` | btree on `(tenant_id, road_condition)` | Tenant roads by condition |

Both GiST indexes are created explicitly. The models set
`spatial_index=False` on `geoalchemy2.Geometry`, so GeoAlchemy does not add a
second index.

The radius helper does not use `idx_waste_locations_geom`. It casts `geom` to
`geography` to measure in metres, and PostgreSQL cannot use an index on the plain
`geom` column for that expression. A radius query needs an expression index on
`geography(geom)`; none exists yet, so it is **planned**.

The unique index on `(tenant_id, idempotency_key)` is the database-level guard
against duplicate rows. The Feature 20 middleware (idempotency) scopes keys by
tenant, actor, method, path and key in Redis, which is a wider scope than the
database index. The database index is the final authority: if two different actors
in one tenant send the same key, the database rejects the second insert. The
middleware is the first filter; the database is the source of truth.

## Migrations

One revision, `0001_locations_postgis`, with `down_revision = None`.

| Step | `upgrade()` | `downgrade()` |
|---|---|---|
| Extension | `CREATE EXTENSION IF NOT EXISTS postgis` | The extension stays |
| Schema | `CREATE SCHEMA IF NOT EXISTS locations` | The schema stays |
| Enum types | Five `locations.*` types | Dropped with `DROP TYPE IF EXISTS` |
| Tables | `waste_locations`, then `road_segments` | `road_segments`, then `waste_locations` |
| Indexes | Six indexes | Dropped before their table |

`alembic/env.py` reads `LOCATIONS_DATABASE_URL`, rewrites an
`postgresql+asyncpg://` URL to `postgresql+psycopg://`, and keeps the Alembic
version table inside the `locations` schema. Autogenerate only looks at tables in
that schema.

`alembic.ini` holds no URL on purpose. Without `LOCATIONS_DATABASE_URL`, Alembic
stops with an error instead of writing to a default database.

!!! note "Planned"
    The migration has not been run against a live database in CI. The repository
    has no test that runs `alembic upgrade head` and `alembic downgrade base`.
    The up → down → up proof is still **planned**.

## Seeding

Two equivalent seed sources exist:

- `services/locations/sql/002_seed_sample_data.sql`, plain SQL.
- `python -m locations_db.seed`, the same data through SQLAlchemy.

Both are idempotent. The rows use fixed UUIDs and the writes end in
`ON CONFLICT (id) DO NOTHING`, so a second run inserts nothing. The Python seeder
prints how many rows it inserted.

The data is deterministic. Timestamps count back from one fixed reference time,
`2026-12-01T12:00:00Z`.

| Seed | Rows | What it covers |
|---|---|---|
| `locations.waste_locations` | 6 | All six amount buckets; `citizen`, `field_agent`, and `iot_bin` sources; one `stale` row observed 10 days back |
| `locations.road_segments` | 4 | All four road conditions; four named road segments in Yaoundé |

The row `11111111-1111-4111-8111-111111111106` is older than the 7-day staleness
rule on purpose. It gives the map a record that must render as stale (Feature 29).
The `stale` value in `report_status` is only data. The job that moves a row from
`active` to `stale` belongs to Feature 23 and is not part of this code.

!!! note "Planned"
    Sample rows are for development only. A production seed, tenant bootstrap, and
    data retention policy are **planned**.

## Query helpers

`services/locations/src/locations_db/queries.py` builds three SQLAlchemy
statements. The module returns `Select` objects; it does not run them and it
opens no connection.

| Builder | Filters | Limit |
|---|---|---|
| `select_waste_locations_in_bbox(min_lon, min_lat, max_lon, max_lat, tenant_id='default', limit=2000)` | `ST_Intersects(geom, ST_MakeEnvelope(..., 4326))` and tenant | 2000 |
| `select_waste_locations_within_meters(longitude, latitude, radius_meters, tenant_id='default', limit=100)` | `ST_DWithin` on `geography` and tenant | 100 |
| `select_road_segments_in_bbox(min_lon, min_lat, max_lon, max_lat, tenant_id='default', limit=2000)` | `ST_Intersects` on road geometry and tenant | 2000 |

The two bounding-box builders also select `ST_AsGeoJSON(geom)`, so a caller can
send the geometry straight to a client without a second query. The radius builder
returns the model rows only.

Every builder filters on `tenant_id`, but the default value is `'default'`. A
caller that forgets the tenant reads the default tenant, not all tenants.

!!! note "Planned"
    There is no HTTP endpoint and no OpenAPI file for Feature 21, because this
    feature owns storage only. If the team wants a read API from this module, it is
    **planned** and needs a contract in `docs/api/`.

## Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `LOCATIONS_DATABASE_URL` | yes | none | PostgreSQL DSN for Alembic and the seeder, for example `postgresql+psycopg://dwms:change-me-local-dev-only@localhost:5432/dwms` |

Both `alembic/env.py` and `locations_db/seed.py` accept an `asyncpg` URL and
rewrite it to `psycopg`, because Alembic and the seeder run synchronously.

!!! note "Planned"
    `LOCATIONS_DATABASE_URL` is not in the root `.env.example` yet, and this branch
    adds no compose service for `services/locations`. Both changes are **planned**.

## Run and test locally

**Before you start:** Python 3.11 or later, and PostgreSQL 16 with PostGIS 3.4 or
later.

```bash
# 1. A local PostGIS database (the container image, not plain postgres)
docker run --rm -d --name dwms-postgis \
  -e POSTGRES_USER=dwms \
  -e POSTGRES_PASSWORD=change-me-local-dev-only \
  -e POSTGRES_DB=dwms \
  -p 5432:5432 \
  postgis/postgis:16-3.4

# 2. Install the module
cd services/locations
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"

# 3. Point at the database
export LOCATIONS_DATABASE_URL="postgresql+psycopg://dwms:change-me-local-dev-only@localhost:5432/dwms"

# 4. Create the schema and indexes, then seed
alembic upgrade head
python -m locations_db.seed
```

**Verify:**

```bash
psql "$LOCATIONS_DATABASE_URL" -c "\dt locations.*"
psql "$LOCATIONS_DATABASE_URL" -c "SELECT count(*) FROM locations.waste_locations;"
psql "$LOCATIONS_DATABASE_URL" -c "\d locations.waste_locations"
```

You should see the two tables, six waste rows, and the line
`idx_waste_locations_geom gist (geom)`.

The seed SQL does the same job without Python:

```bash
psql "$LOCATIONS_DATABASE_URL" -f sql/001_init_postgis.sql
psql "$LOCATIONS_DATABASE_URL" -f sql/002_seed_sample_data.sql
```

`001_init_postgis.sql` also enables `pgcrypto`. The Alembic migration does not,
because PostgreSQL 13 and later include `gen_random_uuid()`.

**Tests:**

```bash
pytest -q
```

The suite needs no database. It pins the amount buckets and road conditions to the
palette identifiers, checks that every enum has its expected values, checks the
seed data (unique UUIDs, valid coordinates, all buckets, all conditions, at least
one active and one stale row), and reads the SQL and migration files to confirm
the extension, the schema, both geometry types, the GiST indexes, the
`ON CONFLICT (id) DO NOTHING` clause, and an `upgrade` and `downgrade` pair.

!!! note "Planned"
    The tests read files and Python objects only. A live-database test, a
    migration round trip, a GiST index proof with `EXPLAIN ANALYZE`, and a CI job
    for this module are all **planned**.

## Limits and known gaps

- **Not merged.** The code is on @SCK2005's fork at `1921eb6`. PR #331 proposes
  it to `main` (replacing the earlier PR #319). The fix is one clean branch with
  only commit `1921eb6`.
- **Table name is open.** The report API work (PR #95) creates
  `locations.waste_reports`. This schema creates `locations.waste_locations`. The
  team must pick one name before both branches merge.
- **Tenant isolation is a filter, not a policy.** `tenant_id` is on both tables
  and leads two indexes, but no row-level security policy exists. **Planned.**
- **`updated_at` does not move by itself.** The column defaults to `now()` on
  insert. No trigger changes it on update, so a writer must set it. **Planned.**
- **No retention or soft delete.** Rows stay until someone deletes them.
  **Planned.**
- **Staleness is stored, not computed.** Feature 23 owns the sweep that sets
  `status = 'stale'`. This schema only holds the value and the `observed_at` time.
- **No production data.** The seed is six sample rows and four sample roads.

## Related

- Implementation: @SCK2005's fork `SCK2005/Distributed-Waste-Management-System`,
  branch `feat/obj1/postgis`, commit `1921eb6`, folder `services/locations/`. Not
  merged into `sas-bergson/Distributed-Waste-Management-System`.
- Pull request: `#331` on `sas-bergson/Distributed-Waste-Management-System`, base
  `main` (replaces the earlier PR #319).
- Catalogue entry: `SUB_MODULES.md`, Group 4, Feature 21 (`feat/obj1/postgis`,
  container `DB`).
- Request for this work: Discussion `#317`.
- Feature 25 palette page: `docs/map/reference/palette.md` on the palette branch.
- ADR for this schema: `docs/architecture/adr/0002-locations-postgis-schema.md`,
  proposed in PR #326. The catalogue calls this deliverable
  `docs/obj1/postgis-adr`; that is the branch name, and the ADR lives under
  `docs/architecture/adr/` with every other ADR.
