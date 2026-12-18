# Waste report API (Feature 18)

**Service:** `locations` · **Owner (IMP):** Fanyi Charllson Fanyi, [@fanyicharllson](https://github.com/fanyicharllson) (user-facing endpoints) · **Status:** stable, in review ([PR #95](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/95))

## Purpose

The Waste report API is the entry point for every waste report in DWMS (Objective 1). Citizens, field agents, supervisors and admins use it to submit a waste location with its estimated amount and type, list and read reports of their district, and update a report as it moves from `open` to `collected`. The IoT/device endpoint for smart bins is the second Feature 18 implementer's part.

## Where it fits

```mermaid
flowchart LR
  App[Citizen / field-agent app] -->|HTTPS + RS256 token| Gateway
  Gateway --> Locations[locations service]
  Locations -->|SQL| DB[(PostgreSQL + PostGIS<br/>schema locations)]
  Locations -.->|fetches public keys, cached 1 h| Auth[Auth / gateway JWKS]
  Map[map viewport, Feature 24] -->|reads| DB
  Analytics[analytics, Features 45/47] -->|polls GET /reports| Locations
  Requests[SPF requests, Feature 30] -->|PATCH status| Locations
```

- **Inbound:** clients through the gateway (Feature 12 issues the tokens); the SPF Requests service updates a report's status; analytics polls `GET /reports?updated_since=…`.
- **Outbound:** the Auth service's JWKS endpoint, only to fetch the public signing keys (no call per request).
- **Data:** its own `locations` schema in PostGIS. The map viewport (Feature 24) reads the table; the layout is agreed in [Discussion #122](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/122).

## API

<swagger-ui src="../../api/locations.yaml"/>

What the contract alone does not show:

- **Authentication.** Every `/reports` call needs `Authorization: Bearer <access token>`. The service checks each token itself (Zero-Trust, ADR-0001): `RS256` only, `iss = dwms-auth-service`, `aud = dwms-microservices`, `exp` / `iat` with 30 s clock tolerance, and the claims `sub`, `role`, `tenant_id`. The reporter of a new report is always taken from the token, never from the body.
- **District isolation.** A user only sees and changes reports of their own district (`tenant_id`); a report from another district answers `404`, as if it did not exist. `admin` sees every district.
- **Permissions.** A `citizen` may only change the `description` of a report they submitted. `field_agent`, `supervisor` and `admin` may change every field.
- **Ordering and pagination.** `GET /reports` returns the newest reports first (`created_at`, then `id`), at most `limit` (default 100, max 500) per page. The next page is requested with the opaque `next_cursor`; it is `null` on the last page. Keyset paging keeps pages stable while new reports arrive.
- **Concurrent updates.** Every report has a `version`, returned as the `ETag` header. `PATCH` must send it back in `If-Match`; the database applies the change only if the version still matches (`UPDATE … WHERE version = n`). Otherwise the answer is `412` and nothing is overwritten.
- **Re-checks.** A field agent who sees the waste again sends `observed_at` in a `PATCH`; it can only move forward and never into the future, so a re-checked report does not go stale (Feature 23).
- **Retries.** `GET` and `PATCH` (with `If-Match`) are safe to retry. `POST` is not idempotent yet: duplicate protection with the `Idempotency-Key` header is Feature 20.
- **Incremental sync.** `updated_since` returns reports created or changed after a time, including those marked `invalid` (reports are never deleted).

## Data model

Schema `locations`, table `waste_reports`, created by the Alembic migration `0001_create_waste_reports` (reversible).

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `tenant_id` | `varchar(100)` | District, from the reporter's token |
| `location` | `geometry(POINT, 4326)` | WGS 84 longitude/latitude; the API exchanges named `latitude` / `longitude` |
| `accuracy_m` | `float`, nullable | GPS accuracy in metres |
| `location_source` | `varchar(20)` | `gps`, `manual_pin`, `sensor` |
| `amount_bucket` | `varchar(20)` | `empty`, `low`, `moderate`, `high`, `overflow` (palette buckets) |
| `waste_type` | `varchar(20)` | `household`, `plastic`, `organic`, `construction`, `electronic`, `hazardous`, `mixed`, `other` |
| `description` | `varchar(500)`, nullable | Free text |
| `status` | `varchar(30)` | `open`, `collection_requested`, `collected`, `invalid` (default `open`) |
| `reporter_id`, `reporter_role` | `varchar` | From the token; role is `citizen`, `field_agent`, `supervisor`, `admin` or `sensor` |
| `observed_at` | `timestamptz` | When the waste was last seen: kept for offline reports, moved forward by a re-check (`PATCH`) |
| `created_at`, `updated_at` | `timestamptz` | Set by the database clock |
| `version` | `integer` | Starts at 1, increases on every update |

Allowed values are enforced by `CHECK` constraints. Indexes: GiST `ix_waste_reports_location` on `location` (map-area queries: 0.14 ms on 20,000 rows, measured with `EXPLAIN ANALYZE`), `(tenant_id, created_at, id)` for listing and `(tenant_id, updated_at)` for incremental sync.

**Events:** none published yet. Consumers poll `GET /reports?updated_since=…` ([Discussion #196](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/196)).

## Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `DATABASE_URL` (or `LOCATIONS_DATABASE_URL`) | yes | `postgresql+psycopg://postgres:postgres@localhost:5432/dwms` | PostGIS database. Any `postgresql+…://` driver (e.g. `asyncpg` from `.env.example`) is switched to `psycopg` |
| `DB_SCHEMA` (or `LOCATIONS_DB_SCHEMA`) | no | `locations` | This service's schema |
| `AUTH_JWKS_URL` | yes, in the cluster | none | Auth JWKS, e.g. `http://gateway:8080/.well-known/jwks.json` |
| `AUTH_PUBLIC_KEY` | for development and tests | none | PEM public key, used instead of JWKS when set |
| `JWKS_CACHE_SECONDS` | no | `3600` | How long fetched keys are cached |
| `JWT_ISSUER` / `JWT_AUDIENCE` | no | `dwms-auth-service` / `dwms-microservices` | ADR-0001 values |
| `JWT_LEEWAY_SECONDS` | no | `30` | Clock tolerance |

The service listens on port `8001`. In Docker Compose it runs `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8001`; the container health check calls `GET /healthz`.

## Errors

Every error is an RFC 9457 Problem Details body (`application/problem+json`); the code below is the end of its `type` URI. Validation errors also list each field in `errors`.

| Code | HTTP status | When |
|---|---|---|
| `validation-error` | 422 | Missing or invalid field, unknown field, malformed JSON (`field: "body"`), future `observed_at` (or, on `PATCH`, one earlier than the current value), bad query parameter or cursor |
| `unauthorized` | 401 | No token, bad signature, algorithm other than RS256, wrong issuer or audience, expired, missing `sub` / `role` / `tenant_id` |
| `forbidden` | 403 | The role may not make this change (e.g. a citizen changing the status) |
| `not-found` | 404 | No report with this id in the caller's district |
| `version-conflict` | 412 | `If-Match` does not match the current version; the response carries the current `ETag` |
| `precondition-required` | 428 | `PATCH` without `If-Match` |
| `internal-error` | 500 | Unexpected failure; the body never contains internal details (they are logged) |
| `auth-unavailable` | 503 | The Auth JWKS endpoint is unreachable; comes with `Retry-After: 5` |
| `auth-not-configured` | 503 | Neither `AUTH_JWKS_URL` nor `AUTH_PUBLIC_KEY` is set |

`GET /healthz` answers `503` with `"database": "unreachable"` when PostGIS is down.

## Run and test locally

```bash
cd services/locations
python -m venv .venv && . .venv/Scripts/activate   # Linux/macOS: .venv/bin/activate
pip install -e ".[dev]"

# a PostGIS database
docker run -d --name dwms-postgis -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=dwms -p 5432:5432 postgis/postgis:16-3.4

# a development key pair and a token (until Feature 12 runs)
python scripts/dev_token.py --role field_agent --tenant district-douala-01

# start
export AUTH_PUBLIC_KEY="$(cat .dev-keys/public.pem)"
alembic upgrade head
uvicorn app.main:app --port 8001          # interactive API: http://localhost:8001/docs

# checks
pytest -q --cov=app                       # 69 tests, 92% line coverage
ruff check . && ruff format --check .
mypy app                                  # strict
```

**Testing.** The 69 unit tests cover the token rules (including the `alg: none` and HS256 key-confusion attacks), validation, district isolation, paging, concurrent updates, re-checks (`observed_at` on `PATCH`), permissions, health and the generated SQL. The service was also run against a live PostGIS database (14/14 checks, migration up/down/up, `EXPLAIN ANALYZE`) and as a Docker image (healthy). The 18/TEST contract tests ([PR #205](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/205)) pass 21/21 against it.

![Feature 18 checks: 64 tests passed, 92% line coverage, ruff and mypy clean](../assets/feature18-test-coverage.png)

*Test run on 17 Dec 2026: `pytest --cov=app` (69 passed, 92% coverage), `ruff check` and `mypy` (strict) clean.*

## Limits and known gaps

- **No events yet:** consumers poll `updated_since`; publishing `report.created` / `report.updated` is a follow-up with Features 36/37 ([Discussion #196](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/196)).
- **No `service` role yet:** background services poll with an `admin` token until ADR-0001 adds a read-only `service` role ([issue #250](https://github.com/sas-bergson/Distributed-Waste-Management-System/issues/250)).
- **Role names** are those of ADR-0001 until [issue #197](https://github.com/sas-bergson/Distributed-Waste-Management-System/issues/197) settles them with RBAC (Feature 16).
- **`POST` is not idempotent** until Feature 20 adds `Idempotency-Key`.
- **The IoT/device endpoint** is the second implementer's part; **photos** are Feature 19; the full schema and seeding are Feature 21; **staleness** is Feature 23.

## Related

- Contract: [`docs/api/locations.yaml`](../../api/locations.yaml)
- Implementation: [PR #95](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/95) · claim [Discussion #51](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/51)
- Token contract: ADR-0001, JWT authentication (Feature 12)
- Contract tests (18/TEST): [PR #205](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/205)
- Guide (18/DOC): `docs/locations/guides/`, from [PR #206](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/206)
- Group design proposal for Feature 18 (v0.2): [PR #318](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/318), `docs/waste-report-api-design.md`
- Storage agreed with dependent features: [Discussion #122](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/122)
