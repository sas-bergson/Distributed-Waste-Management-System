# Viewport Endpoint and Cache Guide

This guide explains how the Map Service viewport endpoint (`GET /v1/viewport`) works in the Distributed Waste Management System (DWMS), how Redis caching keeps repeated map requests fast, and how to test or integrate with the endpoint locally.

---

## 1. Overview and Purpose

### What Is a Map Viewport

When an operator opens the DWMS dashboard map, the rectangular area of the earth currently visible on their screen is called the **viewport**. Instead of naming a city or district, the map describes this visible box using four WGS 84 coordinates (longitude and latitude):

- **Bottom-left (south-west) corner:** `min_lon`, `min_lat`
- **Top-right (north-east) corner:** `max_lon`, `max_lat`

Whenever the operator pans or zooms the map, those four numbers change to match the new area on screen.

![How GET /v1/viewport filters map data to the visible screen](./assets/viewport-bbox-clipping.svg)

### Why Load Only the Visible Map Area

As field agents, citizens, and IoT smart bins submit reports over time, the database can hold tens of thousands of waste locations. Downloading every report in the country on page load would waste bandwidth and freeze the browser.

`GET /v1/viewport` solves this by returning **only** the waste locations that fall inside the current bounding box, capped at a safe per-request limit (`2000` features by default), and caching recent responses in Redis so operators viewing the same area get fast replies without hitting PostgreSQL on every pan.

---

## 2. Prerequisites and Service Dependencies

The viewport endpoint lives in `services/map/` (Python 3.11+ and FastAPI, listening on port `8002` in local development) and coordinates with three parts of the platform:

### PostGIS Spatial Schema (Feature 21)

The Map Service reads waste report points from **PostgreSQL 16 + PostGIS 3.4** (`SRID 4326`). Following the service boundary rule in [CONTRIBUTING.md](../../CONTRIBUTING.md), the Map Service only performs read queries on this read model and never writes or modifies waste reports.

- **Standalone local read model (`services/map/db/read_model.sql`):** Before Feature 21's canonical migration is merged, the local Docker Compose stack creates `locations.waste_locations` (`CREATE TABLE IF NOT EXISTS`), adds the `GiST` spatial index, and inserts four sample points so you can run and test `GET /v1/viewport` right away.
- **Canonical schema alignment (Feature 18 and Feature 21):** In the `locations` service migration (`locations.waste_reports`), the table name is configurable via `WASTE_LOCATIONS_TABLE` (for example `WASTE_LOCATIONS_TABLE=waste_reports`), aliasing `location` (`geometry(POINT, 4326)`) and `observed_at` into the GeoJSON output while filtering out invalidated reports.

### Shared Map Color Palette (Feature 25)

`GET /v1/viewport` returns category identifiers (`amount_bucket` and `road_condition`), **not** hex color codes. Visual styling is owned by `services/map/style/palette.json` (Feature 25, defined in [README.md](../../README.md)) and consumed by the legend and map layers (Features 26 and 40). Keeping hex values out of the viewport payload ensures a palette update never requires changing database rows.

### Redis Cache Service

**Redis 7** stores serialized viewport responses for a short time-to-live (TTL). If Redis is offline or caching is turned off, the Map Service logs a warning and reads directly from PostGIS so the map stays usable.

### Configuration Environment Variables

| Variable | Default (Local Dev) | Purpose |
|---|---|---|
| `LOCATIONS_DATABASE_URL` | `postgresql+asyncpg://dwms:change-me-local-dev-only@localhost:5432/dwms` | Async PostgreSQL/PostGIS connection string |
| `LOCATIONS_DB_SCHEMA` | `locations` | Schema holding the waste locations table |
| `WASTE_LOCATIONS_TABLE` | `waste_locations` | Table queried for viewport points |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL for viewport caching |
| `MAP_CACHE_TTL_SECONDS` | `15` | Cache lifetime in seconds (`0` disables caching) |
| `MAP_MAX_FEATURES_PER_QUERY` | `2000` | Maximum number of features returned in one response |

---

## 3. Requesting Map Data for a Viewport

### Endpoint Path and HTTP Method

```text
GET /v1/viewport
```

- **Local base URL:** `http://localhost:8002`
- **Health check endpoint:** `GET /healthz` (returns `{"status": "ok", "service": "map"}`)
- **OpenAPI contract:** `docs/api/map.openapi.yaml`

### Bounding-Box Query Parameters

| Parameter | Type | Required | Allowed Range | Description |
|---|---|---|---|---|
| `min_lon` | `number` (float) | Yes | `-180` to `180` | Western (left) longitude of the bounding box. Must be strictly less than `max_lon`. |
| `min_lat` | `number` (float) | Yes | `-90` to `90` | Southern (bottom) latitude of the bounding box. Must be strictly less than `max_lat`. |
| `max_lon` | `number` (float) | Yes | `-180` to `180` | Eastern (right) longitude of the bounding box. |
| `max_lat` | `number` (float) | Yes | `-90` to `90` | Northern (top) latitude of the bounding box. |
| `zoom` | `integer` | No | `0` to `22` | Current map zoom level. In Feature 24 it does not filter points; it separates Redis cache keys so Feature 27 clustering can vary responses by zoom. |

### Example Request

```bash
curl "http://localhost:8002/v1/viewport?min_lon=0.0&min_lat=0.0&max_lon=0.1&max_lat=0.1&zoom=14"
```

---

## 4. Understanding the GeoJSON Response

Successful calls return `200 OK` with `Content-Type: application/geo+json` and a standard GeoJSON `FeatureCollection`. If no waste reports fall inside the box, `features` is an empty list (`[]`), which is still a valid `200 OK` response.

### Waste Location Markers and Road Condition Values

Each item in `features` is a GeoJSON `Point` (`coordinates` are ordered `[longitude, latitude]` per the GeoJSON standard) with five properties:

- `id` — UUID of the waste location.
- `amount_bucket` — coarse fill classification mapped to marker fill color, size, and glyph via `palette.json` (`empty`, `low`, `moderate`, `high`, `overflow`, or `unknown` derived when older than 7 days).
- `waste_type` — reported material category (for example `organic`, `plastic`, `mixed`, `metal`).
- `road_condition` — accessibility of the serving road segment mapped to stroke color and line pattern (`good`, `degraded`, `unpaved`, `impassable`).
- `reported_at` — UTC timestamp in ISO-8601 format (`YYYY-MM-DDTHH:MM:SSZ`), used downstream to detect stale reports once older than the configured 168-hour staleness threshold.

### Example Response

Using the seeded local read model, requesting the `0.0` to `0.1` box returns the three sample reports inside that square (and excludes the fourth sample point at `[1.0, 1.0]`):

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "geometry": {
        "type": "Point",
        "coordinates": [0.02, 0.02]
      },
      "properties": {
        "id": "11111111-1111-1111-1111-111111111111",
        "amount_bucket": "low",
        "waste_type": "organic",
        "road_condition": "good",
        "reported_at": "2026-12-01T10:00:00Z"
      }
    },
    {
      "type": "Feature",
      "geometry": {
        "type": "Point",
        "coordinates": [0.05, 0.05]
      },
      "properties": {
        "id": "22222222-2222-2222-2222-222222222222",
        "amount_bucket": "high",
        "waste_type": "plastic",
        "road_condition": "degraded",
        "reported_at": "2026-12-02T11:00:00Z"
      }
    },
    {
      "type": "Feature",
      "geometry": {
        "type": "Point",
        "coordinates": [0.08, 0.08]
      },
      "properties": {
        "id": "33333333-3333-3333-3333-333333333333",
        "amount_bucket": "overflow",
        "waste_type": "mixed",
        "road_condition": "impassable",
        "reported_at": "2026-12-03T12:00:00Z"
      }
    }
  ]
}
```

---

## 5. How Viewport Caching Works

![Viewport request and Redis cache lifecycle](./assets/viewport-cache-flow.svg)

### Redis Cache Lookup and Expiration

For each valid request, `ViewportCache` builds an exact key from the four bounds and zoom level:

```text
viewport:<min_lon>:<min_lat>:<max_lon>:<max_lat>:<zoom_or_na>
```

```mermaid
sequenceDiagram
    participant C as Dashboard / Client
    participant M as Map Service (:8002)
    participant R as Redis 7 Cache
    participant P as PostGIS 3.4

    C->>M: GET /v1/viewport?min_lon=0&min_lat=0&max_lon=0.1&max_lat=0.1
    M->>R: GET viewport:0.0:0.0:0.1:0.1:na
    alt Key found in Redis (within 15s TTL)
        R-->>M: Cached JSON + truncated flag
        M-->>C: 200 OK (X-Cache: HIT, Cache-Control: public, max-age=15)
    else Cache miss
        R-->>M: nil
        M->>P: ST_Intersects + ST_MakeEnvelope (GiST index)
        P-->>M: Matching rows (up to 2001)
        M->>R: SET key (EX = 15s)
        M-->>C: 200 OK (X-Cache: MISS, Cache-Control: public, max-age=15)
    else Redis offline or TTL = 0
        M->>P: Fallback spatial query
        P-->>M: Matching rows
        M-->>C: 200 OK (X-Cache: BYPASS, Cache-Control: no-store)
    end
```

1. When `MAP_CACHE_TTL_SECONDS` is greater than `0` (default `15` seconds), the service checks Redis first.
2. On a **cache miss**, the service queries PostGIS, stores both the `FeatureCollection` and the `truncated` flag in Redis with `EX = MAP_CACHE_TTL_SECONDS`, and returns the response.
3. On a **cache hit**, the service returns the stored JSON directly from Redis without opening a database session.
4. If `MAP_CACHE_TTL_SECONDS=0` or Redis raises a connection error, the service bypasses the cache and serves fresh results from PostGIS.

### Cache Headers and Refresh Behavior

Every `200 OK` response sets three headers so operators, tests, and browser caches know where the payload came from:

| Header | Possible Values | Meaning |
|---|---|---|
| `X-Cache` | `MISS`, `HIT`, `BYPASS` | `MISS` = read from PostGIS and written to Redis; `HIT` = served from Redis; `BYPASS` = caching disabled (`TTL=0`) or Redis unavailable. |
| `X-Truncated` | `"true"`, `"false"` | `"true"` when more matching points exist in PostGIS than `MAP_MAX_FEATURES_PER_QUERY` (`2000`). |
| `Cache-Control` | `public, max-age=15` or `no-store` | Allows short HTTP caching matching `MAP_CACHE_TTL_SECONDS` on `HIT`/`MISS`; sends `no-store` on `BYPASS`. |

> **Note on palette updates and `ETag`:** Because `GET /v1/viewport` returns bucket IDs (`empty`, `low`, `high`, `overflow`) while colors live in `palette.json`, palette version changes (`W/"dwms-palette-<version>"` in Feature 25) update client-side rendering rules independently while viewport data expires every `MAP_CACHE_TTL_SECONDS`.

---

## 6. Spatial Indexing and Map Performance

### PostGIS Bounding-Box Filtering (`GiST` Index)

To keep viewport queries fast, the spatial table defines a PostGIS **GiST** index on the geometry column:

```sql
CREATE INDEX IF NOT EXISTS waste_locations_geom_gix
    ON locations.waste_locations
    USING GIST (geom);
```

When `GET /v1/viewport` runs, `PostgisWasteLocationReader` queries the bounding box with `ST_Intersects` and `ST_MakeEnvelope`:

```sql
SELECT
    id::text AS id,
    amount_bucket,
    waste_type,
    road_condition,
    reported_at,
    ST_AsGeoJSON(geom)::text AS geometry
FROM locations.waste_locations
WHERE ST_Intersects(
    geom,
    ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326)
)
LIMIT :limit;
```

### Keeping Response Time Fast as Reports Grow

- **Index-backed clipping:** PostGIS uses `waste_locations_geom_gix` to skip rows outside the envelope instead of scanning the full table.
- **Bounded payload size:** The reader requests `MAP_MAX_FEATURES_PER_QUERY + 1` rows (`2001` by default). If `2001` rows come back, it returns the first `2000` features and sets `X-Truncated: true` without counting the entire table.

---

## 7. Validation Rules and Error Responses

### Invalid or Missing Bounding-Box Coordinates

`validate_bounds` and FastAPI parameter checks reject malformed requests before touching Redis or PostGIS:

- Any of `min_lon`, `min_lat`, `max_lon`, or `max_lat` is missing, `NaN`, or infinite.
- Longitude is outside `[-180, 180]` or latitude is outside `[-90, 90]`.
- `min_lon >= max_lon` or `min_lat >= max_lat` (zero-area boxes, inverted bounds, and boxes crossing the antimeridian are rejected).
- `zoom` is provided but is not an integer between `0` and `22`.

### Common HTTP Status Codes

| Status Code | When It Happens | Example Response Body |
|---|---|---|
| `200 OK` | Valid viewport request (even if `features` is empty) | `{"type": "FeatureCollection", "features": [...]}` |
| `422 Unprocessable Entity` | Missing parameter, out-of-range coordinate, `min >= max`, or invalid `zoom` | `{"detail": "min_lon and min_lat must be strictly less than max"}` |
| `503 Service Unavailable` | PostgreSQL/PostGIS cannot be reached or the reader is uninitialized | `{"detail": "viewport store unavailable"}` |

---

## 8. Verifying the Endpoint Locally

### Step 1 — Start the Stack with Docker Compose

From the repository root (with Feature 24 checked out or merged):

```bash
docker compose up --build -d
```

Wait a few seconds for `postgres` (PostGIS) and `redis` health checks to pass, then confirm the Map Service is healthy:

```bash
curl http://localhost:8002/healthz
```

Expected output:

```json
{"status":"ok","service":"map"}
```

### Step 2 — Test `MISS` vs `HIT` with `curl`

Run the same viewport request twice within 15 seconds using `curl -i` so you can inspect the response headers:

```bash
# First call — reads from PostGIS and populates Redis
curl -i "http://localhost:8002/v1/viewport?min_lon=0&min_lat=0&max_lon=0.1&max_lat=0.1"

# Second call (within 15s) — served from Redis
curl -i "http://localhost:8002/v1/viewport?min_lon=0&min_lat=0&max_lon=0.1&max_lat=0.1"
```

- On the **first** call, check that `X-Cache: MISS` and `X-Truncated: false` appear in the headers.
- On the **second** call, check that `X-Cache: HIT` is returned with the exact same three GeoJSON features.

### Step 3 — Verify Bounds Validation

Send an inverted bounding box (`min_lon` greater than `max_lon`) to confirm validation returns `422`:

```bash
curl -i "http://localhost:8002/v1/viewport?min_lon=0.5&min_lat=0&max_lon=0.1&max_lat=0.1"
```

---

## 9. Troubleshooting Common Issues

| Symptom | Likely Cause | How to Fix It |
|---|---|---|
| Response is `200 OK` with `"features": []` where reports should exist | Latitude and longitude were swapped in the query string, or the test coordinates lie outside your box. | Remember GeoJSON and the query parameters use **longitude (`X`)** for `min_lon`/`max_lon` and **latitude (`Y`)** for `min_lat`/`max_lat`. For the seeded local sample data, query `0` to `0.1` (or `0` to `1.1` to see all four points). |
| `X-Cache` is always `BYPASS` | `MAP_CACHE_TTL_SECONDS` is set to `0`, or the `redis` container is not reachable at `REDIS_URL`. | Check `docker compose ps` to confirm `redis` is `(healthy)` and verify `MAP_CACHE_TTL_SECONDS` is a positive integer (e.g. `15`). |
| `X-Truncated` header is `"true"` | More than `MAP_MAX_FEATURES_PER_QUERY` (`2000`) waste points exist inside the requested box. | Zoom in to request a smaller bounding box (or use Feature 27 clustering once available at low zoom levels). |
| `422 Unprocessable Entity` on valid-looking coordinates | `min_lon == max_lon` or `min_lat == max_lat` (a single point instead of a box), or `zoom` is a float instead of an integer `0–22`. | Ensure `min_lon < max_lon`, `min_lat < max_lat`, and `zoom` is a whole number from `0` to `22`. |
| `503 Service Unavailable` (`"viewport store unavailable"`) | PostGIS container is down, still initializing, or `LOCATIONS_DATABASE_URL` / table name does not match the database. | Run `docker compose logs postgres map`, verify `postgres` is healthy, and confirm `locations.waste_locations` (or `WASTE_LOCATIONS_TABLE=waste_reports`) exists. |
