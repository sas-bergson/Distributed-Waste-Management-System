# ADR 0002 — Locations PostGIS schema: two tables, typed enums, GiST indexes

- **Status:** Proposed (accept when PR #331 merges into `main`)
- **Date:** 2026-12-01
- **Objective:** 1 — collect waste-location information
- **Feature:** 21 — PostGIS schema & seeding
- **Author:** Asiru Abdullahi Yakubu — DOC role
- **Supersedes:** nothing · **Superseded by:** nothing
- **Implementation:** `services/locations/` on @SCK2005's fork (`SCK2005/Distributed-Waste-Management-System`), branch `feat/obj1/postgis`, commit `1921eb6`. Not merged.
- **Reference page:** `docs/locations/reference/postgis.md` (PR #324)

## Context

Objective 1 sends waste reports from three sources: citizens, field agents, and
IoT bins. Every report carries a position. The map features then ask spatial
questions of that data: which points fall inside this bounding box, which points
are within a radius of a vehicle, and which road segments cross this view.

A plain PostgreSQL table with two float columns can store those points, but it
cannot answer a bounding-box question without reading every row. The catalogue
(`SUB_MODULES.md`, Group 4) therefore gives Feature 21 the container `DB` and a
PostGIS requirement, and `CONTRIBUTING.md` states that a spatial query without a
GiST index is a review blocker.

Five constraints shape the design:

1. **The map renders categories, not measurements.** The amount of waste is a
   bucket, not a number. Colour and glyph come from the palette (Feature 25),
   which keys on fixed string ids. If the database spells a bucket `Clear` and
   the palette spells it `empty`, the renderer finds no style.
2. **Two dimensions on one marker.** A location carries an amount bucket and the
   condition of the road that reaches it. Both must be storable without one
   overwriting the other.
3. **Retries are normal.** A field agent on a weak network sends the same report
   twice. MQTT delivers at least once. A duplicate row is a data defect that the
   map then draws twice.
4. **Staleness has its own clock.** A row is written when the report arrives, but
   the report describes a moment in the past. The 7-day rule uses the moment the
   waste was seen, not the insert time.
5. **Several tenants share one database.** Rows from different tenants must not
   appear on one map.

## Decision

### One schema, two tables

Everything lives in the schema `locations`. One schema keeps the spatial tables
and their enum types in one namespace, so a query can name
`locations.waste_locations` without a search path, and `alembic/env.py` can
restrict autogenerate to that schema.

| Table | Geometry | Holds |
|---|---|---|
| `locations.waste_locations` | `Point, 4326` | One waste report or one bin reading |
| `locations.road_segments` | `LineString, 4326` | One road segment with its access condition |

Points and lines are separate tables because they answer different questions and
have different columns. A road has a name and a condition; a report has an amount,
a waste type, a source and a photo. One shared table with a nullable geometry type
would make every query filter on the geometry class.

### SRID 4326, longitude first

Every geometry column is `geometry(<type>, 4326)`. WGS 84 is what GPS devices and
the reporter app produce, so no reprojection happens on write. The coordinate
order is longitude, latitude, which is the PostGIS order. The seed data and the
query helpers both follow that order: `ST_MakePoint(longitude, latitude)`.

### Enum types, with ids that match the palette

Five PostgreSQL enum types hold the categorical values:

| Type | Values | Shared with |
|---|---|---|
| `locations.amount_bucket` | `empty`, `low`, `moderate`, `high`, `overflow`, `unknown` | Palette bucket ids |
| `locations.road_condition` | `good`, `degraded`, `unpaved`, `impassable` | Palette road ids |
| `locations.waste_type` | organic, plastic, metal, glass, mixed, hazardous, construction, electronic, other | Report API (values still to be agreed; see Open questions) |
| `locations.location_source` | `citizen`, `field_agent`, `iot_bin` | Report API |
| `locations.report_status` | `active`, `stale`, `resolved`, `rejected` | Report API, staleness sweep (values still to be agreed; see Open questions) |

A database enum rejects a value the application invents, and the Python models
read the same values from `locations_db/enums.py`, so one list of strings serves
the database, the models and the palette. The cost is a migration for every new
value; that cost is accepted because these lists are small and stable.

`unknown` is stored, not derived. The palette also derives `unknown` from report
age, so a row can carry a measured bucket and still render as unknown when it is
old. The two uses agree on the id and differ in meaning; the renderer's rule wins
for display.

### Tenant column first in the indexes

Both tables carry `tenant_id varchar(64) not null default 'default'`. Two indexes
lead with it: `(tenant_id, status)` and `(tenant_id, road_condition)`. A query
that filters on tenant before geometry keeps the GiST index selective.

Row-level security is **not** part of this decision. Tenant isolation today is a
`WHERE tenant_id = ...` clause that the caller must add, and the helpers default
to `'default'`. A caller that forgets the argument reads the default tenant
instead of failing. This is a **known risk** that crosses features: the JWT scope
resolver in Feature 20 has the same shape (a missing tenant claim becomes
`'default'`). The intended behaviour is to **fail closed** — a missing tenant
should raise an error, not silently read the default tenant. A policy and a
non-default fallback are **planned**.

### GiST index on each geometry column

`idx_waste_locations_geom` and `idx_road_segments_geom` are GiST indexes, created
explicitly by the migration and declared in the models.

The models set `spatial_index=False` on `geoalchemy2.Geometry`, so GeoAlchemy does
not create a second, redundant index under its own name. One geometry column, one
spatial index, and the index name is readable in `\d`.

### Idempotency by partial unique index

`idx_waste_locations_idempotency` is a unique index on
`(tenant_id, idempotency_key)` with the predicate `idempotency_key IS NOT NULL`.
A retry with the same key and tenant cannot insert a second row, and a report
without a key is unaffected because nulls never enter a partial index.

The `idempotency_key` column is `varchar(255)`, matching the Feature 20
middleware, which accepts keys of 1 to 255 characters. A key longer than 255
characters passes neither layer.

The database index is the final authority on idempotency. The Feature 20
middleware scopes keys by tenant, actor, method, path and key in Redis, which is
a wider scope than the database index. Two different actors in one tenant who send
the same key would collide in the database but not in Redis. The database index
is the source of truth; the middleware is the first filter. This matches the
Feature 20 ADR (once it exists).

The seed uses a different mechanism for the same goal: fixed UUIDs and
`ON CONFLICT (id) DO NOTHING`.

### Two timestamps with different jobs

| Column | Written by | Used for |
|---|---|---|
| `observed_at` | the reporter or sensor | the 7-day staleness rule (Feature 23) |
| `created_at` | the database default | audit |
| `updated_at` | the database default | audit |

`updated_at` has a default but no trigger, so it does not move on update. A writer
that changes a row must set it. A trigger is **planned**.

### One reversible Alembic revision

`0001_locations_postgis` has no parent. `upgrade()` creates the extension, the
schema, the five enum types, both tables and all six indexes. `downgrade()` drops
the indexes, then the tables, then the types. The Alembic version table lives in
the `locations` schema.

`alembic.ini` holds no URL. The environment reads `LOCATIONS_DATABASE_URL` and
rewrites an `asyncpg` DSN to `psycopg`, because Alembic runs synchronously.

Plain SQL scripts `001_init_postgis.sql` and `002_seed_sample_data.sql` do the
same work without Python, for a reviewer who wants to read the DDL as SQL.

### Deterministic seed

The seed holds 6 waste locations and 4 road segments. The waste rows cover all six
amount buckets and all three sources. The road rows cover all four conditions. One
waste row is 10 days old, so the map has a record that must render as stale.

Timestamps count back from one fixed reference time, `2026-12-01T12:00:00Z`, and
the ids are fixed UUIDs. Two runs against the same database leave the same rows.

## Consequences

**Positive**

- A bounding-box query on either table can use a GiST index instead of a
  sequential scan.
- The ids the database stores are the ids the palette and the API use, so no
  translation layer sits between storage and rendering.
- A retried report cannot duplicate a point.
- The seed is repeatable, so map and frontend work can start before real data
  exists, and a reviewer sees the same picture on every machine.
- The migration reverses, so a failed change can be undone.

**Negative / accepted costs**

- **Two sources of DDL.** The migration and `001_init_postgis.sql` describe the
  same schema. They can drift. The test suite reads both files but does not
  compare them column by column; a drift check is **planned**.
- **No row-level security.** Isolation depends on every caller passing the tenant.
- **No `updated_at` trigger.** A careless update leaves the audit column behind.
- **Enums need migrations.** Adding a waste type means a new revision.
- **Road condition is stored twice.** `waste_locations.road_condition` and
  `road_segments.road_condition` describe related facts and can disagree. The
  point column is what a reporter saw at that spot; the segment column is the
  road's own state. The page states the difference; no rule reconciles them.
- **The table name is not settled.** PR #95 creates `locations.waste_reports`.
  This schema creates `locations.waste_locations`. Both cannot stand. The team
  must pick one before either branch merges.

## Alternatives considered

| Alternative | Rejected because |
|---|---|
| One `waste_reports` table for reports and roads | A line and a point need different columns and different queries; a shared table adds a geometry-type filter to every query. |
| Text columns with `CHECK` constraints instead of enum types | Duplicates the value list in three places (DDL, models, palette) with no single source; a typo passes the check only if it is in the list. |
| Store colours or style tokens with the row | Colour is a rendering decision and belongs to the palette (Feature 25). A stored colour goes stale when the palette changes. |
| Document store (MongoDB) instead of PostGIS | Bounding-box and radius search, plus joins to road segments, are the workload; PostGIS indexes those directly. |
| `geography` columns instead of `geometry` | WGS 84 storage is small and the map projects anyway. The radius helper casts to `geography` only where metres matter. |
| Separate database per service | The catalogue gives Feature 21 the `DB` container; a second database multiplies migrations and backups for one schema. |
| Partition by tenant from day one | No tenant volume is known yet. Partitions add migration work and lock the key. Revisit when one tenant holds most rows. |
| Serial ids instead of UUIDs | Reports are created on clients that may retry offline; a UUID is generated before the first send, which makes the idempotency key and the primary key usable together. |

## Open questions

- **Table name.** `locations.waste_reports` (PR #95) or `locations.waste_locations`
  (this schema). Decision owner: the Feature 18 and Feature 21 implementers.
- **Waste type and report status values.** The schema defines `waste_type` values
  (organic, plastic, metal, glass, mixed, hazardous, construction, electronic,
  other) and `report_status` values (active, stale, resolved, rejected). The
  Feature 18 API tests, the tutorial and the middleware tests use `waste_type`
  "household" and statuses open, collection_requested, collected, invalid. These
  two sets do not match. The values must be reconciled before this ADR is
  accepted — either the schema adopts the API values or the API adopts the schema
  values. Decision owner: Feature 18 and Feature 21 implementers, in a
  Discussion.
- **Tenant fallback.** Should a missing tenant raise, instead of reading
  `'default'`? (Known risk; intended behaviour is to fail closed.)
- **Retention.** How long are `resolved` and `rejected` rows kept?
- **Partitioning.** Is a monthly partition on `observed_at` needed once the table
  grows?

## References

- `SUB_MODULES.md` → Group 4, Feature 21 (`feat/obj1/postgis`,
  `test/obj1/postgis-schema`, `docs/obj1/postgis-adr`), container `DB`, week W3
- `CONTRIBUTING.md` → PostgreSQL 16 with PostGIS 3.4+, and the rule that a
  spatial query without a GiST index is a review blocker
- Implementation: `services/locations/` at commit `1921eb6` — `alembic/`,
  `sql/001_init_postgis.sql`, `sql/002_seed_sample_data.sql`,
  `src/locations_db/{models,enums,queries,seed,seed_data}.py`,
  `tests/test_postgis_schema_and_seed.py`
- Pull request: `#331` (base `main`, replaces the earlier PR #319)
- Reference page and its review thread: `#324`
- Related decision: ADR 0001 — palette ids (`empty` … `unknown`,
  `good` … `impassable`)
