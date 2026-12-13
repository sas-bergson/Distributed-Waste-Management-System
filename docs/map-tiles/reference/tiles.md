# Vector tiles for the map endpoint (Feature 28)

**Service:** `map-tiles` · **Owner (IMP):** Asiru Abdullahi Yakubu (@eddin2005) · **Status:** draft

## Purpose

The `map-tiles` service serves waste locations and road segments as Mapbox Vector
Tiles (MVT) under `/{z}/{x}/{y}.mvt`. One tile request returns the features of one
map tile for one tenant. The map, the dashboard and the reporter app use it to
draw Objective 2's colour-coded map. The service sends bucket names, not colours,
so the palette stays the only place that defines colour.

## Where it fits

```mermaid
flowchart LR
  C[map client] -->|"GET /tiles/z/x/y.mvt<br/>Bearer token"| S[map-tiles]
  S --> T[tile builder]
  T --> D[(feature store)]
  T --> E[MVT encoder]
  E --> G[gzip + ETag]
  G --> C
  P[palette.json<br/>Feature 25] -.->|"client resolves<br/>bucket to colour"| C
```

The service reads its own feature data only. It never reads another service's
database. It does not read `palette.json`; the client applies the palette to the
bucket names in the tile.

## API

The service has no OpenAPI file in `docs/api/` yet, so this page has no
`swagger-ui` block. The endpoint is described here.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/tiles/{z}/{x}/{y}.mvt` | One vector tile for the caller's tenant |
| `GET` | `/healthz` | Liveness check; returns `{"status": "ok"}` |
| `GET` | `/metrics` | Prometheus text: request counter by status and a duration histogram |

### Tile request

- `z`, `x`, `y` are integers. `z` is 0 to 22. `x` and `y` are 0 to `2^z - 1`.
- `layers` is an optional comma-separated list. Allowed values are `waste` and
  `roads`. No value means both layers, in that order. Repeats are removed. An
  unknown layer is a 400 error.
- `Authorization: Bearer <token>` is required. The token selects the tenant, and
  the database filter uses that tenant. A tile never contains another tenant's
  features.
- Tile geometry uses extent 4096.

### Responses

| Status | Body | Headers |
|---|---|---|
| 200 | gzip-compressed MVT | `Content-Type: application/vnd.mapbox-vector-tile`, `Content-Encoding: gzip`, `ETag`, `Cache-Control`, `Vary` |
| 204 | empty | `ETag`, `Cache-Control`, `Vary` |
| 304 | empty | `ETag`, `Cache-Control`, `Vary`; sent when `If-None-Match` matches |
| 400 | `application/problem+json` with `type`, `title`, `status`, `detail`, `param` | none |
| 401 | `application/problem+json` | `WWW-Authenticate: Bearer` |

Every tile response carries `Cache-Control: private, max-age=60,
stale-while-revalidate=300, no-transform` and `Vary: Authorization`. A tile is
built for one tenant, so no shared cache may store it. The directive is private
until the CDN (Feature 7) is shown to forward validators correctly (ADR 0002 D10).

The `ETag` is a strong hash of the tile bytes, cut to 16 characters. The ETag for
an empty tile is derived from `z`, `x`, `y`, the tenant and the requested layers,
so two tenants or two layer selections never share an empty-tile validator.

### Layer and attribute contract

| Layer | Geometry | Properties |
|---|---|---|
| `waste` | Point | `waste_id`, `amount_bucket`, `road_condition`, `waste_type`, `reported_at`, `stale`, `request_state` |
| `roads` | LineString | `road_id`, `road_condition`, `name` |

`amount_bucket` is one of `empty`, `low`, `moderate`, `high`, `overflow`,
`unknown`. `road_condition` is one of `good`, `degraded`, `unpaved`, `impassable`.
`request_state` is one of `none`, `requested`, `assigned`, `in_progress`,
`collected`, `rejected`, `cancelled`.

The payload has no colour key and no tenant key. A test enforces both. Colour is
resolved by the client's style layer from `palette.json` (Feature 25), so a palette
change does not invalidate cached tiles.

## Data model

This increment uses an in-memory store in `app/store.py`; it has no database yet.

| Record | Fields |
|---|---|
| `WasteLocation` | `waste_id`, `tenant_id`, `lon`, `lat`, `amount_bucket`, `road_condition`, `waste_type`, `reported_at`, `stale`, `request_state` |
| `RoadSegment` | `road_id`, `tenant_id`, `coords` (list of lon/lat pairs), `road_condition`, `name` |

The store is seeded with two tenants, `tenant-a` and `tenant-b`, so the tests can
show tenant isolation. A token table in the same module maps a bearer token to a
tenant. The service publishes no events and consumes none.

The tile builder projects each feature into tile space, keeps points inside the
tile plus a small margin, keeps road segments whose bounding box meets the tile
box, and drops everything else. Empty tiles cost one 204 and no payload.

Production reads `ST_AsMVTGeom` / `ST_AsMVT` against the PostGIS tables with a GiST
index; that plan is in ADR 0002 and is not part of this increment.

## Configuration

The increment has no environment variables.

| Setting | Value | Where |
|---|---|---|
| Port | 8087 | `Dockerfile` and the `uvicorn` command |
| Tile extent | 4096 | `EXTENT` in `app/tiles.py`; passed to the encoder |
| Maximum zoom | 22 | `MAX_ZOOM` in `app/tiles.py` |
| Allowed layers | `waste`, `roads` | `VALID_LAYERS` in `app/tiles.py` |
| Tokens | Development token table | `TOKENS` in `app/store.py` |

## Errors

| Status | `detail` | When |
|---|---|---|
| 400 | `z must be between 0 and 22` | Zoom out of range |
| 400 | `x must be between 0 and <limit> for z=<z>` | Column out of range for the zoom |
| 400 | `y must be between 0 and <limit> for z=<z>` | Row out of range for the zoom |
| 400 | `unknown layer '<name>'` | `layers` names a layer other than `waste` or `roads` |
| 401 | `missing or invalid bearer token` | No `Authorization` header, or not a bearer header |
| 401 | `invalid token` | Token is not in the table |

Every 400 and 401 answer is `application/problem+json` and carries the field name
in `param` where the problem is about one value.

## Run and test locally

```bash
python -m pip install -r services/map-tiles/requirements.txt
cd services/map-tiles && python -m pytest tests -q
uvicorn app.main:app --host 127.0.0.1 --port 8087
```

In another shell:

```bash
curl -s -D - -o tile.mvt \
  -H "Authorization: Bearer token-a" \
  http://127.0.0.1:8087/tiles/14/8531/6123.mvt
```

Sixteen tests run against the FastAPI test client:

| Test | Checks |
|---|---|
| T01 | Status 200, MVT content type, gzip, ETag and cache headers |
| T02 | The tile decodes, has both layers, and extent 4096 |
| T03 | Attribute names and values stay in the contract; no colour or tenant key |
| T04 | A tile far from the data answers 204 with an empty body |
| T05 | Out-of-range zoom and column answer 400 as problem JSON with `param` |
| T06 | A repeat request with `If-None-Match` answers 304 |
| T07 | Two tenants get different payloads for the same tile |
| T08 | A request with no token answers 401 with `WWW-Authenticate` |
| T09 | A zoom-20 tile still contains the seeded waste point |
| T10 | `layers=roads` returns the roads layer only |
| health | `/healthz` answers 200 |
| T13 | 200, 204 and 304 carry `private` cache directives, no `public`, `no-transform`, and `Vary: Authorization` |
| T14 | The empty-tile ETag differs by tenant and by `layers`, and a foreign validator does not get a 304 |
| T15 | The 64-pixel buffer admits a point 0.9 buffer widths outside the tile and rejects one 1.1 buffer widths outside |
| T16 | A buffered waste point is kept and projected past `EXTENT`; a road crossing the seam is kept |
| metrics | `/metrics` exposes `tile_request` series |

## Limits and known gaps

- The store is in memory and seeded with fixed records. There is no PostGIS query,
  no `ST_AsMVT`, and no GiST index in this increment.
- The tile buffer is extent-relative (64 of 4096 grid units, about 1.56 %), applied
to both point and road filtering. It is not a width in screen pixels, so its
geographic size grows with the zoom level.
- The token table is a development aid in `app/store.py`. Real authentication and
  tenant claims belong to the gateway (Feature 3).
- No rate limit, no shared cache, and no per-tile observer beyond the two
  Prometheus series.
- `Vary: Authorization` is set, but a shared cache that ignores `Vary` and
  `private` would still leak tiles. Only the gateway and the CDN configuration can
  enforce that, so Feature 7 must confirm it before caching turns public.
- The performance test at 200 requests per second (T11) and the GiST `EXPLAIN`
  check (T12) from ADR 0002 need PostGIS and are not run here.
- The service is not yet in `docker-compose.yml`; the Compose block belongs to the
  Feature 1 owner.
- No OpenAPI file exists for this service in `docs/api/` yet.

## Related

- ADR 0002 — Vector tiles for the map endpoint: `docs/architecture/adr/0002-mvt-tiles.md`
  (pull request #240)
- Palette and style tokens: `docs/map/reference/palette.md` (pull request #243)
- Service code: `services/map-tiles/app/main.py`, `app/tiles.py`, `app/store.py`,
  `app/auth.py`
- Tests: `services/map-tiles/tests/test_tiles.py`
- Pull request: #246
- DOC guide: `docs/map-tiles/guides/` is not written yet.
