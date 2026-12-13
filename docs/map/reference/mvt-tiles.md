# MVT Tile Endpoint

**Feature ID:** 28  
**Role:** IMP  
**Objective:** 2 – Colour-coded map of waste volume and road condition  
**Service:** `map-tiles`  
**Depends on:** Feature 24 (Viewport)

## Purpose

The Map Tiles service provides Mapbox Vector Tiles (MVT) so map clients can render waste locations and road conditions efficiently. Clients request only the tiles they need using standard `z/x/y` coordinates.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/v1/api/tiles/{z}/{x}/{y}.mvt` | Tenant-authenticated binary Mapbox Vector Tile |
| `GET` | `/healthz` | Health check |
| `GET` | `/` | Service information |

The tile endpoint requires a bearer JWT signed with `JWT_SECRET` and containing a non-empty `tenant_id` claim. Tile responses use `Cache-Control: private, max-age=60` and `Vary: Authorization`.

Waste features expose the numeric `fill_pct` property from Locations. The map client applies the agreed display buckets; the tile service does not replace it with a categorical `amount` value.

**OpenAPI specification:** [map-tiles.yaml](../../api/map-tiles.yaml)

<swagger-ui src="../../api/map-tiles.yaml"/>

### Path parameters

| Name | Type | Description |
|------|------|-------------|
| `z` | integer | Zoom level (0–22) |
| `x` | integer | Tile column, from 0 to 2^z - 1 |
| `y` | integer | Tile row, from 0 to 2^z - 1 |

### Responses

- **200** – Binary MVT (`application/vnd.mapbox-vector-tile`)
- **400** – Invalid tile coordinates
- **401** – Missing, invalid, or expired bearer token
- **403** – Token has no `tenant_id` claim
- **503** – JWT secret or MVT encoder is unavailable

## Current implementation status

- FastAPI service skeleton and MVT encoding are in place.
- The current point is placeholder data; connect tenant-filtered Feature 24 / PostGIS data before serving real records.
- No tile cache or automated tests are included yet.

## Run locally

```bash
cd services/map-tiles
pip install -r requirements.txt
export JWT_SECRET="replace-with-a-local-secret"
uvicorn app.main:app --reload --port 8000
```

In PowerShell, set `$env:JWT_SECRET = "replace-with-a-local-secret"` before starting Uvicorn. `JWT_ALGORITHM` defaults to `HS256`.

```text
Health: http://127.0.0.1:8000/healthz
OpenAPI UI: http://127.0.0.1:8000/docs
Tile: http://127.0.0.1:8000/v1/api/tiles/10/500/500.mvt
```

Build the container from the repository root:

```bash
docker build -t dwms-map-tiles -f services/map-tiles/Dockerfile services/map-tiles
docker run --rm -p 8000:8000 -e JWT_SECRET=replace-with-a-local-secret dwms-map-tiles
```

## Related documents

- OpenAPI: [docs/api/map-tiles.yaml](../../api/map-tiles.yaml)
- Service code: [`services/map-tiles/`](../../../services/map-tiles/)
