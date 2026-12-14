# MVT tile endpoint (Feature 28)

**Service:** `map-tiles` · **Owner (IMP):** Takow Brilliant Cheery (@cheerybrilliant) · **DOC assembly:** Asiru Abdullahi Yakubu (ICTU20261113, @eddin2005) · **Status:** draft — written from the owner's code (PR #268); earlier drafts by Asiru were withdrawn in favour of Brilliant's work · **Owner review:** pending — the owner has not confirmed this page

## Purpose

Instead of one large GeoJSON response, Feature 28 serves small vector tiles (Mapbox Vector Tiles, MVT). The client asks only for the tiles it shows. Tiles stay small, cache well, and carry bucket *names*, not colours — the client applies the palette (Feature 25) at render time.

## Where it fits

```mermaid
flowchart LR
  Client --> Gateway --> Tiles[map-tiles service<br/>Feature 28]
  Tiles --> PostGIS[(PostGIS<br/>Feature 21)]
  Tiles --> Cache[(tile cache)]
  Client --> Palette[palette tokens<br/>Feature 25]
```

Feature 28 is the one dedicated-service feature in Group 5 (`DS map-tiles`, `SUB_MODULES.md`, depends on 24). It reads the same Feature 21 data as the viewport endpoint.

## API

From the owner's OpenAPI spec `docs/api/map-tiles.yaml` (v0.1.0, in PR #268) and `services/map-tiles/app/main.py`. Embed the spec once it lands on this branch:

```
<swagger-ui src="../../api/map-tiles.yaml"/>
```

| Method | Path | Description |
|---|---|---|
| `GET` | `/v1/api/tiles/{z}/{x}/{y}.mvt` | Tenant-authenticated binary Mapbox Vector Tile |
| `GET` | `/healthz` | Health check |
| `GET` | `/` | Service information (`{"service":"map-tiles","feature":28,"status":"running"}`) |

Path parameters: `z` zoom 0-22; `x`, `y` tile column/row, each `0` to `2^z - 1`.

Authentication: a bearer JWT signed with `JWT_SECRET` (`JWT_ALGORITHM`, default `HS256`), with a non-empty `tenant_id` claim. Responses use `Cache-Control: private, max-age=60` and `Vary: Authorization`.

Waste features expose the numeric `fill_pct` property from Locations. The client applies the agreed display buckets (Feature 25); the tile service does not replace it with a categorical `amount` value.

| Status | When |
|---|---|
| 200 | Binary MVT, `application/vnd.mapbox-vector-tile` |
| 400 | Invalid tile coordinates |
| 401 | Missing, invalid, or expired bearer token |
| 403 | Token has no `tenant_id` claim |
| 503 | `JWT_SECRET` not configured, or MVT encoder unavailable |

## Data model

No new source tables. Tiles are generated from Feature 21 tables with PostGIS MVT functions (`ST_AsMVT`) clipped to the tile bounds. Generated tiles go in a cache (in memory, Redis, or a tile cache store — owner to confirm).

## Configuration

From `services/map-tiles/app/main.py`:

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `JWT_SECRET` | yes | none | Signing secret for tenant tokens; missing -> 503 |
| `JWT_ALGORITHM` | no | `HS256` | JWT signature algorithm |

See the status table in API above (400/401/403/503). `require_tenant()` in `app/main.py` raises 401 for a missing/invalid token, `WWW-Authenticate: Bearer`, 403 for a token with no `tenant_id`, and 503 when `JWT_SECRET` is unset.

## Run and test locally

From the owner's branch (`services/map-tiles/`):

```bash
cd services/map-tiles
pip install -r requirements.txt
export JWT_SECRET="replace-with-a-local-secret"
uvicorn app.main:app --reload --port 8000
# health: http://127.0.0.1:8000/healthz ; tile: http://127.0.0.1:8000/v1/api/tiles/10/500/500.mvt
docker build -t dwms-map-tiles -f services/map-tiles/Dockerfile services/map-tiles
```

Tests present in the owner's branch: `services/map-tiles/tests/test_main.py` (health without auth, 401 without token, invalid token). The TEST deliverable `test/obj2/tile-e2e` remains planned.

## Limits and known gaps

- Owner's own status note: FastAPI skeleton and MVT encoding in place; current points are placeholder data — connect tenant-filtered Feature 24 / PostGIS data before serving real records. No tile cache yet.
- Design record: ADR 0002 (draft by Asiru, PR #240 closed, kept in the closed PR). The DOC deliverable for this feature is `docs/obj2/tiles-adr` — Brilliant to confirm whether he adopts ADR 0002 or writes his own.
- Asiru's earlier tile drafts (PRs #246 and #240) were closed by Asiru in Brilliant's favour on 13 Dec 2026; the work stays in those closed PRs and Asiru's local backup.
- Tiles must carry names, not colours, so a palette change never forces a tile rebuild.

## Related

- [Viewport endpoint and cache](viewport.md) (Feature 24) — the feature this one depends on
- Palette page: `docs/map/reference/palette.md`, "Palette loader and style tokens" (Feature 25). The page arrives with PR #243, so it is not a link here yet.
- Catalogue entry: `SUB_MODULES.md`, Group 5, Feature 28 (`feat/obj2/mvt-tiles`, DS `map-tiles`, depends on 24)
- Owner's pull request: #268 (upstream, base `feat/obj2/mvt-tiles`)
