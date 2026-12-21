# DWMS Geo Store & Location Data Service (`services/locations`)

**Feature:** #21 — PostGIS Schema, Seeding & Geo Store Data Service  
**Objectives:** Objective 1 (Waste-Location Collection), Objective 2 (Spatial Map Queries), Objective 3 (SPF Request Persistence & Lifecycle)  
**Stack:** Python 3.11+ · FastAPI · SQLAlchemy 2 (Async) · GeoAlchemy2 · Alembic · PostgreSQL 16 + PostGIS 3.4 · Redis 7

---

## Overview

The **Geo Store Data Service** is the spatial persistence and REST API backbone of the Distributed Waste Management System (DWMS). Rather than allowing downstream microservices (`map`, `requests`, `gateway`, `analytics`) to query PostgreSQL directly, this service encapsulates all spatial storage, progressive location discovery, Redis viewport caching, rate limiting, and Compare-And-Swap (CAS) request state transitions behind a versioned HTTP API.

### Key Architectural Highlights
* **Schema Isolation:** Divides data into two PostgreSQL schemas (`locations` and `requests`) with **no cross-schema foreign keys**, respecting microservice ownership boundaries while maintaining logical UUID links.
* **Progressive Location Discovery (`< 8m` Proximity Clustering):**
  * `BEFORE INSERT` trigger (`locations.assign_location()`): Checks `ST_DWithin(loc.location::geography, NEW.location::geography, 8.0)` within the same `tenant_id`. If a registered location exists within 8 meters, the report attaches to it and updates its denormalized `current_amount_bucket`, `primary_waste_type`, and `last_reported_at`.
  * `AFTER INSERT` trigger (`locations.location_from_report()`): If no location exists within 8 meters (`location_id IS NULL`), a new waste site is automatically registered in `locations.locations` and linked back to the report.
* **Two-Dimensional Map Support:** Serves GiST-indexed GeoJSON `FeatureCollection` endpoints for both **Dimension A** (waste locations + 7-day staleness grey-out rule) and **Dimension B** (serving road segment conditions: `GOOD`, `DEGRADED`, `UNPAVED`, `IMPASSABLE`).
* **Atomic Redis Rate Limiting:** Protects ingestion via Lua-backed sliding-window per-user report limits and a daily location-discovery quota (**max 2 newly discovered locations per UTC day per citizen**), with automatic slot refunding on transaction rollback.
* **Optimistic Locking & Audit Trail:** Enforces `expected_version` Compare-And-Swap (CAS) checks on SPF request state transitions (`REQUESTED → ASSIGNED → IN_PROGRESS → COLLECTED / REJECTED / CANCELLED`), appends immutable entries to `requests.request_audit_logs`, and resets a location's `current_amount_bucket` to `EMPTY` upon `COLLECTED`.

---

## Directory Structure

```text
services/locations/
├── .env.example              # Environment variable template
├── Dockerfile                # Multi-stage/slim container with healthcheck
├── docker-compose.yml        # Standalone local stack (PostGIS + Redis + API)
├── pyproject.toml            # Pinned dependencies, Ruff & mypy strict config
├── alembic.ini               # Alembic migration configuration
├── alembic/
│   ├── env.py
│   └── versions/
│       └── 0001_init_postgis_schemas_and_triggers.py
├── app/
│   ├── main.py               # FastAPI entrypoint
│   ├── config.py             # Pydantic v2 BaseSettings
│   ├── database.py           # Async SQLAlchemy engine & session dependency
│   ├── redis_client.py       # Redis pool & tenant spatial cache invalidation
│   ├── models.py             # SQLAlchemy + GeoAlchemy2 ORM models
│   ├── schemas.py            # Pydantic v2 request/response DTOs
│   ├── rate_limiter.py       # Atomic Redis Lua sliding-window & daily discovery limiters
│   ├── exceptions.py         # X-Request-ID middleware & uniform JSON error handlers
│   ├── seed.py               # Idempotent development data seeder
│   └── routers/
│       ├── health.py         # GET /healthz
│       ├── locations.py      # Spatial bbox/radius search, detail, update, report history
│       ├── reports.py        # Waste report ingestion + offline sync idempotency
│       ├── roads.py          # Road segment condition queries & reporting
│       └── requests.py       # SPF request CRUD, CAS transitions & audit logs
└── tests/
    ├── conftest.py
    ├── test_health_and_errors.py
    ├── test_spatial_discovery.py
    ├── test_rate_limiters.py
    └── test_requests_and_roads.py

```

---

## Getting Started

### 1. Run with Docker Compose (Recommended)

From `services/locations/`:

```bash
cp .env.example .env
docker compose up --build -d

```

This starts:

* **PostGIS (`postgis:16-3.4`)** on port `5432`
* **Redis (`redis:7.4-alpine`)** on port `6379`
* **Geo Store API (`dwms-geo-store`)** on port `8001` (automatically runs `alembic upgrade head` on startup)

Verify service health:

```bash
curl http://localhost:8001/healthz
# {"status":"ok","postgis":"up","redis":"up"}

```

Interactive OpenAPI / Swagger docs are available at:

* **Swagger UI:** `http://localhost:8001/docs`
* **ReDoc:** `http://localhost:8001/redoc`

### 2. Seed Sample Data (Idempotent)

Populate sample waste locations (including a >7-day stale site and <8m proximity cluster) and road segments for default tenant `11111111-1111-1111-1111-111111111111`:

```bash
docker compose exec geo-store python -m app.seed

```

### 3. Local Python Development (Without Docker for API)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
# Update DATABASE_URL and REDIS_URL in .env to point to localhost
alembic upgrade head
uvicorn app.main:app --reload --port 8001

```

---

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `8001` | HTTP port exposed by Uvicorn |
| `DATABASE_URL` | `postgresql+asyncpg://dwms:...@postgis:5432/dwms_geo` | Async PostgreSQL/PostGIS DSN |
| `REDIS_URL` | `redis://redis:6379/0` | Redis DSN for viewport caching & rate limiting |
| `CACHE_TTL_SECONDS` | `300` | TTL (seconds) for cached GeoJSON viewport queries |
| `PROXIMITY_MATCH_METERS` | `8.0` | Radius (meters) used to snap reports to existing locations |
| `STALE_THRESHOLD_DAYS` | `7` | Days without a report before a location renders as `UNKNOWN` (stale) |
| `RATE_LIMIT_REPORTS_MAX` | `10` | Max waste reports per user per rolling window |
| `RATE_LIMIT_REPORTS_WINDOW_SECONDS` | `3600` | Sliding-window duration in seconds |
| `RATE_LIMIT_DAILY_DISCOVERIES_MAX` | `2` | Max new waste locations a user can discover per UTC day |

---

## API Endpoints Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/healthz` | Liveness/readiness check verifying PostGIS and Redis connectivity |
| `GET` | `/api/v1/locations` | Spatial `bbox` or `lat/lon/radius_m` search returning GeoJSON `FeatureCollection` (Redis cached) |
| `GET` | `/api/v1/locations/{id}` | Retrieve single location metadata, current bucket, and staleness flag |
| `PATCH` | `/api/v1/locations/{id}` | Update `display_name`, `description`, or `status` (`ACTIVE`, `ARCHIVED`, `MERGED`) |
| `GET` | `/api/v1/locations/{id}/reports` | Paginated historical `waste_reports` associated with a location |
| `POST` | `/api/v1/waste-reports` | Submit waste report (idempotent on `client_report_id`, rate-limited, triggers discovery) |
| `GET` | `/api/v1/road-segments` | Spatial `bbox` query returning `LineString` GeoJSON for road conditions (Redis cached) |
| `POST` | `/api/v1/road-segments` | Create a serving road segment with accessibility condition |
| `POST` | `/api/v1/requests` | Create an SPF collection request (`REQUESTED`) with idempotency key & initial audit entry |
| `GET` | `/api/v1/requests` | List/filter SPF requests by `state`, `location_id`, or `tenant_id` |
| `GET` | `/api/v1/requests/{id}` | Fetch an SPF request along with its ordered `audit_logs` |
| `PATCH` | `/api/v1/requests/{id}/state` | Advance SPF request state using CAS `expected_version` and append audit log |

### Uniform Error Envelope

All 4xx/5xx responses return a structured JSON payload with distributed tracing correlation (`X-Request-ID`):

```json
{
  "error": {
    "code": "RATE_LIMIT_EXCEEDED",
    "message": "Daily location discovery limit reached (max 2 new locations per UTC day).",
    "request_id": "9f2c7b1e-3a8d-4e11-9c02-5b6a1d8e4f90",
    "path": "/api/v1/waste-reports"
  }
}

```

---

## Quality Gates & Testing

Run the linter, static type checker, and async integration test suite (requires running PostGIS and Redis instances):

```bash
# Lint & format check
ruff check .
ruff format --check .

# Strict static type checking
mypy app

# Run full pytest suite (applies Alembic migrations & uses Redis DB 15)
pytest -v

```
