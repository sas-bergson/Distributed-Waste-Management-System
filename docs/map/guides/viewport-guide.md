# Loading map data for the visible viewport (Feature 24)

**Service:** `map` · **Owner (DOC):** Asangwa Promise Tamia (`ICTU20241312`, `@asangwapromise-commits`)

---

## 1. Purpose

When an operator pans or zooms the DWMS dashboard map, the browser requests **only** the waste locations inside the rectangular screen area currently visible (the **viewport**) instead of downloading every report in the country at once.

In this guide you will start the local Map service (`GET /v1/viewport`), request GeoJSON features for a WGS 84 bounding box (`min_lon`, `min_lat`, `max_lon`, `max_lat`, and optional `zoom`), verify how Redis caches repeat views, and troubleshoot common failure modes.

![How GET /v1/viewport loads only the visible map area](assets/viewport-bbox.svg)

---

## 2. Before you start

Make sure you have:

- **Docker Engine 24+** with **Docker Compose v2** (`docker compose`) and `curl`.
- The Feature 24 Map service checked out (`services/map/` on local port `8002`, OpenAPI contract in `docs/api/map.openapi.yaml`; technical reference in `docs/map/reference/viewport.md` once merged).

Key facts about how the viewport works:

- **No hard-coded colours in the payload:** `GET /v1/viewport` returns bucket and road identifiers (`amount_bucket`: `empty`, `low`, `moderate`, `high`, `overflow`, or `unknown`; `road_condition`: `good`, `degraded`, `unpaved`, `impassable`). Visual colours, marker glyphs, and line patterns come from `services/map/style/palette.json` (Feature 25; technical reference in `docs/map/reference/palette.md`).
- **Bounded spatial queries:** Queries use `ST_Intersects` + `ST_MakeEnvelope` (SRID `4326`) backed by a PostGIS `GiST` index and cap each response at `MAP_MAX_FEATURES_PER_QUERY` (default `2000`).
- **Tenant isolation & cache privacy:** In multi-tenant deployments behind the gateway (`Authorization: Bearer <YOUR_API_TOKEN>`), viewport responses belong to the caller's municipality/district. Cache keys must be scoped per tenant (`viewport:<tenant_id>:<min_lon>:<min_lat>:<max_lon>:<max_lat>:<zoom_or_na>`) and responses must carry `Cache-Control: private, max-age=<ttl>` so a shared proxy or CDN never serves one district's markers to another. *(Current standalone Feature 24 limit in PR #153: the local prototype keys on `viewport:<bbox>:<zoom>` and emits `public, max-age=15` pending tenant-guard alignment with Feature 17 and Feature 18.)*

```mermaid
sequenceDiagram
    participant C as Dashboard / Operator
    participant M as Map Service (:8002)
    participant R as Redis 7 Cache
    participant P as Spatial Store (PostGIS)

    C->>M: GET /v1/viewport?min_lon=0&min_lat=0&max_lon=0.1&max_lat=0.1&zoom=14
    M->>R: GET viewport key (TTL = 15s)
    alt Found in Redis
        R-->>M: Cached FeatureCollection + truncated flag
        M-->>C: 200 OK (X-Cache: HIT)
    else Cache miss
        R-->>M: nil
        M->>P: GiST bounding-box query (limit 2001)
        P-->>M: Matching features
        M->>R: SET key (EX = 15s)
        M-->>C: 200 OK (X-Cache: MISS)
    else Redis unavailable or MAP_CACHE_TTL_SECONDS=0
        M->>P: Direct fallback query
        P-->>M: Matching features
        M-->>C: 200 OK (X-Cache: BYPASS, Cache-Control: no-store)
    end
```

---

## 3. Steps

### Step 1 — Start the local Map stack

From the repository root, start PostGIS, Redis, and the Map service:

```bash
docker compose up --build -d
curl http://localhost:8002/healthz
```

Wait until `/healthz` returns `{"status":"ok","service":"map"}`.

### Step 2 — Request a map viewport

Query the `0.0` to `0.1` bounding box (passing a fictional token placeholder `<YOUR_API_TOKEN>` when calling through the authenticated gateway):

```bash
curl -i \
  -H "Authorization: Bearer <YOUR_API_TOKEN>" \
  "http://localhost:8002/v1/viewport?min_lon=0.0&min_lat=0.0&max_lon=0.1&max_lat=0.1&zoom=14"
```

| Parameter | Required | Allowed range | Meaning |
|---|---|---|---|
| `min_lon` | Yes | `-180` to `180` | Western (left) longitude; must be strictly `< max_lon`. |
| `min_lat` | Yes | `-90` to `90` | Southern (bottom) latitude; must be strictly `< max_lat`. |
| `max_lon` | Yes | `-180` to `180` | Eastern (right) longitude. |
| `max_lat` | Yes | `-90` to `90` | Northern (top) latitude. |
| `zoom` | No | integer `0` to `22` | Separates Redis cache entries by zoom level so Feature 27 clustering can vary payloads by zoom. |

### Step 3 — Re-run within 15 seconds to test the cache, then clean up

Run the exact same `curl -i` command a second time within `15` seconds (`MAP_CACHE_TTL_SECONDS`) to hit Redis. When finished testing locally, stop the containers:

```bash
curl -i "http://localhost:8002/v1/viewport?min_lon=0.0&min_lat=0.0&max_lon=0.1&max_lat=0.1&zoom=14"
docker compose down
```

---

## 4. Verify

You will see `HTTP/1.1 200 OK` with `Content-Type: application/geo+json` and three viewport headers:

- **First request:** `X-Cache: MISS` and `X-Truncated: false` (read from PostGIS, stored in Redis for `15` seconds).
- **Second request (within 15 s):** `X-Cache: HIT` with the identical GeoJSON `FeatureCollection` served from Redis without querying PostGIS.
- **Sample GeoJSON body:** Using the local seeded sample data (`services/map/db/read_model.sql`), you will see the three waste points inside `[0.0, 0.1]` (`[0.02, 0.02]` `low`/`good`, `[0.05, 0.05]` `high`/`degraded`, `[0.08, 0.08]` `overflow`/`impassable`), while `[1.00, 1.00]` outside the box is excluded:

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "geometry": { "type": "Point", "coordinates": [0.02, 0.02] },
      "properties": {
        "id": "11111111-1111-1111-1111-111111111111",
        "amount_bucket": "low",
        "waste_type": "organic",
        "road_condition": "good",
        "reported_at": "2026-12-01T10:00:00Z"
      }
    }
  ]
}
```

> **Coordinate order:** GeoJSON `coordinates` are always `[longitude, latitude]`. An empty area returns `"features": []` with `200 OK`.

---

## 5. Troubleshoot

| What you see | Likely cause | Safe fix |
|---|---|---|
| `200 OK` with `"features": []` where reports exist | Latitude and longitude were swapped, or the points sit outside your box. | Pass **longitude** in `min_lon`/`max_lon` and **latitude** in `min_lat`/`max_lat`. With local sample data, query `0.0` to `0.1` (or `0.0` to `1.1` for all four points). |
| `422 Unprocessable Entity` | A bound is missing, outside `[-180, 180]` / `[-90, 90]`, `min >= max` (zero-area, inverted, or crossing the antimeridian), or `zoom` is outside `0–22`. | Ensure `min_lon < max_lon`, `min_lat < max_lat`, and `zoom` is a whole integer `0–22`. |
| `X-Cache` is always `BYPASS` | `MAP_CACHE_TTL_SECONDS` is `0`, or the `redis` container is unreachable at `REDIS_URL`. | Run `docker compose ps` to confirm `redis` is `(healthy)` and set `MAP_CACHE_TTL_SECONDS=15`. |
| `X-Truncated: true` | More than `MAP_MAX_FEATURES_PER_QUERY` (`2000`) points match the requested box. | Zoom in to request a smaller bounding box (or use Feature 27 clustering at low zoom). |
| `503 Service Unavailable` (`viewport store unavailable`) | PostGIS is still starting, unreachable, or table configuration does not match the database schema. | Check `docker compose logs postgres map` and verify `LOCATIONS_DATABASE_URL` and `WASTE_LOCATIONS_TABLE`. |

Return to [Map guides](index.md) or the [Map service overview](../index.md).
