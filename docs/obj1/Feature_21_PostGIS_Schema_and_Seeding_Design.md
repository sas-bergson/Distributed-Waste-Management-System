# Feature 21 — PostGIS Schema and Seeding

> **Document status:** Draft v0.1 — requirements baseline for review  
> **Project:** Distributed Waste Management System (DWMS)  
> **Feature ID:** 21  
> **Feature group:** Group 4 — Locations  
> **Documentation branch:** `docs/obj1/postgis-adr`  
> **Implementation branch:** `feat/obj1/postgis`  
> **Testing branch:** `test/obj1/postgis-schema`

---

## 1. Purpose

This document defines the requirements and verification expectations for Feature 21: **PostGIS Schema and Seeding**. It is intended to serve as the shared technical reference for the implementation and testing work.

The feature establishes the spatial database structures needed to store and query geographical information used by the Distributed Waste Management System (DWMS).

Implementers should use this document to guide the database schema, spatial configuration, indexes, and seed-data work. Testers should use the requirements and acceptance criteria to verify that the implementation satisfies the agreed specification.

> **Specification rule:** Requirements marked **Confirmed** are supported by the project's supplied README, CONTRIBUTING guide, or SUB_MODULES file. Items marked **Proposed** or **To be decided** must be reviewed before they are treated as binding implementation requirements.

## 2. Scope

### 2.1 In scope

Feature 21 covers:

- PostgreSQL and PostGIS database setup for the spatial data required by DWMS.
- Definition of the spatial database schema and its data structures.
- Storage of waste-location geographic information.
- Spatial data configuration, including geometry representation and coordinate reference system.
- Spatial indexes required for geographical queries.
- Database seed data and the procedure for loading it.
- Verification that the schema, spatial capabilities, indexes, and seed data are correctly installed.

### 2.2 Related features

The Group 4 description identifies Feature 21's schema as being used by:

- **Feature 18 — Waste Report API**
- **Feature 24 — Viewport Endpoint and Cache**
- **Feature 48 — Full-text Search**

Feature 22 (MQTT Ingestion) and Feature 23 (Staleness TTL) are also listed with Feature 21 as a dependency in the feature allocation table.

The exact dependency order must be confirmed because the Feature 21 row itself lists Feature 18 as a dependency, while the Group 4 description says Feature 18 reads the schema supplied by Feature 21. See [Open decisions](#12-open-decisions).

### 2.3 Out of scope

Unless the project coordinator explicitly changes the allocation, this feature does not own:

- The waste-report HTTP API implementation (Feature 18).
- Photo upload and object-storage implementation (Feature 19).
- Idempotency behaviour in the reporting API (Feature 20).
- MQTT ingestion implementation (Feature 22).
- Staleness/TTL behaviour (Feature 23).
- Map viewport endpoint and caching implementation (Feature 24).

Feature 21 must provide the database structures and documented integration contract needed by dependent features, without taking ownership of their application logic.

## 3. Project technology baseline

The project contribution guide specifies the following database baseline:

| Component | Project-specified version / requirement | Status |
|---|---|---|
| PostgreSQL | 16 | Confirmed |
| PostGIS | 3.4 or later | Confirmed |
| Spatial index | GiST | Required |
| Spatial functions | `ST_DWithin`, `ST_Intersects`, `ST_AsGeoJSON` | Required examples |
| ORM / database access for locations service | SQLAlchemy 2 and GeoAlchemy2 | Listed in project service stack |
| Migration tool | Alembic | Listed in project service stack |

The project guide states that spatial queries must use PostGIS functions and must be backed by a GiST index. A viewport query without an index is identified as a review blocker.

## 4. Data requirements

### 4.1 Waste-location information

The project README defines a waste location as a georeferenced point or small polygon where waste has been deposited or accumulated.

The project describes the following waste-location attributes:

- Geographic position.
- Estimated waste amount or amount bucket.
- Waste type.
- Reporter.
- Timestamp.
- Status.

The project objectives also identify field agents, citizens, and IoT/smart-bin sensors as possible sources of waste-location information.

The exact database table names, column names, SQL data types, nullability, key strategy, and relationships are not prescribed in the currently supplied project files. They must be agreed and recorded before implementation is treated as final.

### 4.2 Road-condition information

The project includes road-condition information used to represent accessibility to a waste location. The README identifies examples such as good/paved, degraded, unpaved, and impassable/blocked.

The exact database representation and relationship between road-condition data and waste locations remain to be decided by the team.

### 4.3 SPF requests and audit data

The CONTRIBUTING guide lists SPF requests and an audit trail among the data stored in PostgreSQL/PostGIS. It also states that `locations` and `requests` are separate schemas and that a service must not reach directly into another service's database.

The ownership and exact table definitions for these records must be agreed with the relevant feature owners. Feature 21 should not introduce cross-service foreign keys without an explicit architecture decision.

## 5. Spatial data requirements

The implementation must use PostGIS for geographical storage and spatial operations.

The following requirements are established by the project baseline:

- **SP-01 — Spatial extension:** The database environment must have the PostGIS extension available and enabled for the database/schema arrangement approved by the team.
- **SP-02 — Spatial storage:** The schema must support storage of the geographic position of waste locations using an agreed PostGIS geometry representation.
- **SP-03 — Spatial querying:** The database design must support the spatial operations required by dependent features, including distance and intersection queries.
- **SP-04 — GeoJSON output:** The design must support conversion of spatial results to GeoJSON using `ST_AsGeoJSON` where required by map-related functionality.
- **SP-05 — Spatial indexing:** Spatial columns used by spatial queries must have GiST indexes. The relevant query plans should be checked during verification.
- **SP-06 — Coordinate reference system:** The geometry type and SRID must be explicitly selected, documented, and used consistently. The project files supplied so far do not specify the SRID; this is an open decision.

## 6. Schema design requirements

The implementation design must document, at minimum:

- Schema and table names.
- Column names and SQL/PostGIS data types.
- Primary keys and foreign keys, where applicable.
- Required and optional fields.
- Nullability and default values.
- Unique, check, and other applicable constraints.
- Geometry type and SRID for each spatial column.
- Spatial and non-spatial indexes.
- Relationships between waste locations and any road-condition data.
- Ownership boundaries between the `locations` and `requests` schemas.

A final entity-relationship diagram (ERD) should be included once the schema has been agreed.

## 7. Migration requirements

The project service stack lists Alembic as the migration tool for the locations service.

The implementation must provide version-controlled database migration files for the schema changes introduced by this feature. The final documentation must state:

- Required prerequisites.
- How to configure the database connection without exposing credentials.
- How to apply migrations to a clean database.
- How to check the current migration revision.
- How to roll back, where rollback is supported.
- How to handle a failed migration safely.

Exact commands and migration paths must be added after they are confirmed from the implementation repository.

## 8. Seeding requirements

Feature 21 includes database seeding. The seed-data design must be documented and agreed with the implementation and testing owners.

The final specification must identify:

- Which records or geographical examples are seeded.
- Whether the seed data is for local development, automated tests, demonstrations, or more than one of these purposes.
- The source of any geographical data and its licence/usage conditions.
- How to run the seed process.
- How to verify that the expected records and geometries were inserted.
- Whether the seed process can safely be run more than once.

No specific geographic dataset, coordinates, table names, or seed command is assumed in this draft.

## 9. Verification and acceptance criteria

The tester should verify the following criteria against the final approved schema and implementation.

| ID | Acceptance criterion | Evidence expected |
|---|---|---|
| AC-01 | PostgreSQL 16 and the agreed PostGIS 3.4+ version can be used to initialise the database. | Database version and PostGIS version query output. |
| AC-02 | The PostGIS extension is installed and available. | Successful extension check. |
| AC-03 | All tables and columns in the approved schema specification exist with the documented types and constraints. | Schema inspection or automated schema tests. |
| AC-04 | Waste-location records can store the agreed geometry type and SRID. | Insert and read-back test using approved sample geometry. |
| AC-05 | Required GiST indexes exist on the spatial columns used by spatial queries. | Index inspection and query-plan evidence. |
| AC-06 | Required spatial operations, including the agreed use of `ST_DWithin` and `ST_Intersects`, return correct results for controlled test data. | Automated or reproducible SQL test results. |
| AC-07 | Spatial results can be converted to GeoJSON using `ST_AsGeoJSON` where required. | Example query output and validation. |
| AC-08 | Migrations can create the approved schema on a clean database. | Migration execution log and schema verification. |
| AC-09 | The agreed seed process inserts the expected data and can be verified. | Seed execution log and data checks. |
| AC-10 | The seed process behaves according to the agreed repeat-run policy. | Repeat-run test results. |

The tester must update this table if the approved schema introduces additional constraints or behaviours. Acceptance criteria must not contradict the final approved design.

## 10. Security and operational considerations

- Database credentials must be supplied through environment configuration or the project's approved secrets mechanism; credentials must not be committed to the repository.
- Seed data must not contain real personal information unless the project has explicitly approved its use.
- Database access must respect the service ownership boundaries described in the project contribution guide.
- Any change to the agreed database technology baseline or architecture must be reviewed and recorded through an Architecture Decision Record (ADR).

## 11. References

- DWMS `README.md` — project objectives, glossary, architecture, and data requirements.
- DWMS `CONTRIBUTING.md` — technology versions, service stack, data-store ownership, and spatial-index requirements.
- DWMS `SUB_MODULES.md` — Feature 21 allocation and related feature dependencies.
- [PostGIS Documentation](https://postgis.net/documentation/)
- [PostGIS Introduction Workshop](https://postgis.net/workshops/postgis-intro/)
- [PostgreSQL 16 Documentation](https://www.postgresql.org/docs/16/)

## 12. Open decisions

The following items must be resolved with the project coordinator and relevant implementation/testing owners before this document is baselined as the final specification.

| ID | Decision required | Why it matters | Owner / status |
|---|---|---|---|
| OD-01 | Confirm Feature 21 dependency order relative to Feature 18. | The Group 4 description says Feature 18 reads the Feature 21 schema, but the Feature 21 allocation row lists Feature 18 as a dependency. | Coordinator — Open |
| OD-02 | Confirm the exact schema/table ownership and boundaries, especially `locations` versus `requests`. | Prevents duplicated ownership and cross-service database coupling. | Coordinator + implementers — Open |
| OD-03 | Select the geometry type(s) and SRID. | Required for consistent storage, distance calculations, and map output. | Implementer + coordinator — Open |
| OD-04 | Confirm the complete table/column/constraint design. | Needed to make the schema contract precise and testable. | Implementer — Open |
| OD-05 | Confirm the migration directory and Alembic command workflow. | Needed for reproducible setup and rollback instructions. | Implementer — Open |
| OD-06 | Select the seed dataset, source, and intended use. | Needed for reproducible development and test environments. | Implementer + tester — Open |
| OD-07 | Confirm seed repeat-run behaviour and expected seed counts. | Needed for reliable automated verification. | Implementer + tester — Open |
| OD-08 | Confirm whether any additional spatial indexes or query patterns are required beyond the project-mandated GiST indexing. | Ensures performance expectations are testable. | Implementer + tester — Open |

## 13. Change history

| Version | Date | Description |
|---|---|---|
| 0.1 | 2026-11-28 | Initial requirements draft based on the supplied DWMS project files. |
