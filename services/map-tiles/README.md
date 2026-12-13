# Map Tiles Service

Dedicated service that serves **Mapbox Vector Tiles (MVT)** for the Distributed Waste Management System (DWMS).

**Feature:** 28 (IMP)  
**Objective:** 2 – Colour-coded map of waste volume and road condition  
**Container:** `map-tiles`

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Service information |
| `GET` | `/healthz` | Health check |
| `GET` | `/v1/api/tiles/{z}/{x}/{y}.mvt` | Tenant-authenticated MVT |

The tile endpoint requires an `Authorization: Bearer <JWT>` header. The token must be signed with the configured `JWT_SECRET` and include a non-empty `tenant_id` claim. Responses use `Cache-Control: private` and `Vary: Authorization`.

Waste tile features use the numeric `fill_pct` property so the map client can apply the agreed buckets.

The canonical OpenAPI document lives at [`docs/api/map-tiles.yaml`](../../docs/api/map-tiles.yaml). The technical reference and rendered API are in [`docs/map/`](../../docs/map/).

## Quick start (local)

```bash
cd services/map-tiles
pip install -r requirements.txt
export JWT_SECRET="replace-with-a-local-secret"
uvicorn app.main:app --reload --port 8000
```

On PowerShell, set the variable with `$env:JWT_SECRET = "replace-with-a-local-secret"` before starting Uvicorn. `JWT_ALGORITHM` defaults to `HS256`.

```text
Health: http://127.0.0.1:8000/healthz
OpenAPI: http://127.0.0.1:8000/docs
Tile: http://127.0.0.1:8000/v1/api/tiles/10/500/500.mvt
```

Build from the repository root:

```bash
docker build -t dwms-map-tiles -f services/map-tiles/Dockerfile services/map-tiles
docker run --rm -p 8000:8000 -e JWT_SECRET=replace-with-a-local-secret dwms-map-tiles
```

## Tests

From `services/map-tiles`, install the development dependencies and run the service tests:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Current status and limitations

- FastAPI service skeleton and MVT encoding are in place.
- The current point is placeholder data; connect tenant-filtered data from Feature 24 / PostGIS before serving real records.
- Tile response caching is private and varies by `Authorization`.

## Related documentation

- [Map documentation landing page](../../docs/map/index.md)
- [Technical reference](../../docs/map/reference/mvt-tiles.md)
- [Canonical OpenAPI spec](../../docs/api/map-tiles.yaml)
