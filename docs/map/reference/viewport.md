# Viewport endpoint and cache (Feature 24)

**Service:** `map` · **Owner (IMP/DOC):** Asangwa Promise Tamia (`ICTU20241312`, @asangwapromise-commits) · **DOC assembly:** Asiru Abdullahi Yakubu (ICTU20261113, @eddin2005) · **Status:** draft — owner guide PR #153; endpoint code not yet on this branch

## Purpose

Feature 24 gives the map one viewport endpoint. The client sends the map bounds and the zoom level. The service returns only the waste locations inside those bounds, already styled with the palette (Feature 25). A client never asks for the whole table, so a large city stays fast.

## Where it fits

```mermaid
flowchart LR
  Client --> Gateway --> Map[services/map<br/>viewport endpoint]
  Map --> PostGIS[(PostGIS store<br/>this feature)]
  Map --> Palette[palette loader<br/>Feature 25]
  Map --> Redis[(Redis cache)]
  Map -.->|"returns GeoJSON"| Client
```

Feature 24 is independent. It does not depend on Feature 21. It does not depend on any other feature.

The endpoint reads location data through its own store. It never writes to another feature's schema. It uses the palette loader as a library. It calls no other HTTP service.

## API

From the owner's guide (PR #153, branch `docs/obj2/asangwapromise-commits/viewport-guide`). The endpoint is `GET /v1/viewport` on the local map service (port `8002`). The OpenAPI contract is `docs/api/map.openapi.yaml` in the owner's code branch; it is not on this branch yet, so there is no `swagger-ui` block here yet.

Request parameters:

| Parameter | Required | Range | Meaning |
|---|---|---|---|
| `min_lon` | yes | -180 to 180 | Western longitude; must be `< max_lon` |
| `min_lat` | yes | -90 to 90 | Southern latitude; must be `< max_lat` |
| `max_lon` | yes | -180 to 180 | Eastern longitude |
| `max_lat` | yes | -90 to 90 | Northern latitude |
| `zoom` | no | integer 0-22 | Separates cache entries by zoom; Feature 27 clustering varies by zoom |

Response: `200 OK`, `Content-Type: application/geo+json`, one GeoJSON `FeatureCollection`. Each feature carries **identifiers, not colours**: `amount_bucket` (`empty`, `low`, `moderate`, `high`, `overflow`, `unknown`), `road_condition` (`good`, `degraded`, `unpaved`, `impassable`), `waste_type`, `reported_at`, `id`. The client applies the palette (Feature 25).

Headers: `X-Cache: HIT|MISS|BYPASS`, `X-Truncated: true|false`.

Cache: Redis, key `viewport:<tenant_id>:<min_lon>:<min_lat>:<max_lon>:<max_lat>:<zoom_or_na>`, TTL `MAP_CACHE_TTL_SECONDS` (default 15s). Responses carry `Cache-Control: private, max-age=<ttl>` so no shared proxy serves one tenant's markers to another. Each response is capped at `MAP_MAX_FEATURES_PER_QUERY` (default 2000); `X-Truncated: true` on overflow.

## Data model

No new tables in other features. This feature reads only its own location tables. It does not read Feature 21 tables. It reads them through PostGIS spatial predicates such as `ST_Within` / `ST_Intersects`. Every spatial query must use a GiST index; a viewport query without an index is a review blocker (see `CONTRIBUTING.md`). Redis holds short-lived viewport responses, keyed by bounds, zoom, filters, and palette version.

## Configuration

Planned — confirm names with the owner before anyone relies on them.

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `DATABASE_URL` | yes | none | PostGIS connection (gateway/service config) |
| `REDIS_URL` | yes | none | Viewport cache |
| `MAP_CACHE_TTL_SECONDS` | no | 15 | Redis viewport cache lifetime; `0` disables cache (BYPASS) |
| `MAP_MAX_FEATURES_PER_QUERY` | no | 2000 | Result cap per request; response sets `X-Truncated` |
| `LOCATIONS_DATABASE_URL` / `WASTE_LOCATIONS_TABLE` | yes | none | This feature's own PostGIS connection and its own read table (owner guide troubleshooting) |

## Errors

Planned table — fill from the implementation. Expected cases:

| Code | HTTP status | When |
|---|---|---|
| validation error | 422 | Missing/out-of-range bound, `min >= max`, or zoom outside 0-22 (owner guide Troubleshoot) |
| `viewport store unavailable` | 503 | This feature's PostGIS store starting/unreachable or table config mismatch |
| Tenant isolation | — | Cache keys are tenant-scoped; one tenant never sees another's markers |

## Run and test locally

From the owner's guide (`docker compose up --build -d`, service on port 8002, `/healthz` returns `{"status":"ok","service":"map"}`):

```bash
docker compose up --build -d
curl http://localhost:8002/healthz
curl -i "http://localhost:8002/v1/viewport?min_lon=0.0&min_lat=0.0&max_lon=0.1&max_lat=0.1&zoom=14"
# run the same curl again within 15s -> X-Cache: HIT
docker compose down
```

## Viewport e2e test emphasis — tests by @SCK2005 on `test/obj2/viewport-e2e`

Feature 21 author: @SCK2005 (Sandra Colleh Kayeh). She did this work on her fork: branch `test/obj2/viewport-e2e`, file `tests/e2e/test_viewport_e2e.py`, commit `108fb0d`. TEST role for Feature 24: @mohaM904.
File: `tests/e2e/test_viewport_e2e.py` (commit `108fb0d`).

Feature 24 itself is independent. It does not need Feature 21 to run. It does not read Feature 21 tables. These tests check this service alone on port 8002.

The tests call the running service at `MAP_BASE_URL`
(default `http://localhost:8002`). They check:

- `GET /healthz` returns `200` and `{"status": "ok", "service": "map"}`.
- `GET /v1/viewport` returns a GeoJSON `FeatureCollection`.
  Each feature is a `Point` inside the requested bounds.
  Each feature has `id`, `amount_bucket`, `waste_type`,
  `road_condition`, and `reported_at`.
- The same query returns `X-Cache: MISS` first, then `X-Cache: HIT`.
- Different zoom values use different cache entries.
- Nine bad requests return `422`: a missing bound, inverted bounds,
  out-of-range latitude or longitude, and zoom outside the range.

Known gap: one test expects `Cache-Control: public, max-age=...`.
That is the old prototype behaviour. The design above says
`private, max-age=<ttl>` with a tenant-scoped cache key.
Confirm the correct header with the owner, then fix the test or the code.

Run the tests when the service is up:

```bash
MAP_BASE_URL=http://localhost:8002 pytest tests/e2e/test_viewport_e2e.py
```

## Limits and known gaps

- Independent feature. It is not blocked by Feature 21 or by any other feature.
- OpenAPI file `docs/api/map.openapi.yaml` lives in the owner's code branch (PR #153); embed it here once merged.
- Owner guide known gap: the local prototype keys cache on `viewport:<bbox>:<zoom>` and emits `public, max-age=15` pending tenant-guard alignment with Features 17/18. The target design above (tenant-scoped key, `private` cache) is the agreed direction.
- Clustering (Feature 27) and tiles (Feature 28) build on this endpoint; their contracts must not change this response shape without an ADR.

## Related

- Palette page: `docs/map/reference/palette.md`, "Palette loader and style tokens" (Feature 25). The page arrives with PR #243, so it is not a link here yet.
- Catalogue entry: `SUB_MODULES.md`, Group 5, Feature 24 (`feat/obj2/viewport`, PS map, independent)
- TEST emphasis: `test/obj2/viewport-e2e`, `tests/e2e/test_viewport_e2e.py` (`108fb0d`), by @SCK2005 (Sandra Colleh Kayeh), Feature 21 author. Test credit only. Feature 24 does not depend on Feature 21. Feature 24 TEST role: @mohaM904
- Owner guide (DOC, PR #153): `docs/map/guides/viewport-guide.md` on branch `docs/obj2/asangwapromise-commits/viewport-guide` (commit `c3572e0`) — linked here, not copied
