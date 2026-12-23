# ADR 0003: Vector tiles (MVT) for the map service

**Status:** Proposed (accept on merge of `feat/obj2/mvt-tiles`)

**Date:** 2026-12-23

**Objective:** 2 — produce a colour-coded map of waste volume and road condition

**Feature:** 28 — MVT tile endpoint (`map-tiles` service)

**Author:** DAMEN NJATENG STEVE DOC ROLE

**Supersedes:** nothing · **Superseded by:** nothing

**Specification:** `README.md` → Map & Color Palette Specification

**Implementation:** `services/map-tiles/` (branch `feat/obj2/mvt-tiles`)


## Context

Objective 2 requires one interactive map that shows how much waste is at each location and how reachable its road is, and that stays responsive as the number of reports grows. The README requires viewport-scoped loading, clustering at low zoom, and spatially indexed queries so rendering cost stays flat.

Feature 24 provides the viewport endpoint, `GET /v1/viewport`, documented in `docs/api/`. As specified today:

- It returns a GeoJSON `FeatureCollection` of points inside a bounding box (`min_lon`, `min_lat`, `max_lon`, `max_lat`, optional `zoom`).
- Each feature carries `id`, `amount_bucket`, `waste_type`, `road_condition` and `reported_at`.
- The query is capped by `MAP_MAX_FEATURES_PER_QUERY` (default 2000). When more features exist, the response sets `X-Truncated: true`.
- Responses are cached in Redis for `MAP_CACHE_TTL_SECONDS`, and the `X-Cache` header reports `HIT`, `MISS` or `BYPASS`.
- `zoom` only separates cache entries. The endpoint does not cluster, apply palette colours, or serve tiles.
- Boxes that cross the antimeridian are rejected.

This design has three limits that matter for Objective 2:

1. **Payload and truncation.** The response grows with the number of locations in view, and above the cap, features are silently left out of the map (signalled only by a header).
2. **Re-fetching.** Each pan or zoom requests a new bounding box, so the client downloads and parses a new JSON document each time.
3. **No per-zoom shaping.** Clustering and simplification at low zoom (a README requirement) are not part of this endpoint.

The palette (ADR 0001, Feature 25) adds two constraints on whatever serves map data:

- `services/map/style/palette.json` is the only place colours, glyphs and sizes are defined, and no component may spell a colour. Whoever renders the data must therefore receive bucket values or palette tokens, not hex codes.
- The palette ETag (`W/"dwms-palette-<version>"`) is how the viewport cache is invalidated when the palette version changes. A tile cache has the same dependency.

Staleness is also a rendering rule: a report older than the palette's `staleness.ttl_hours` (168 hours) resolves to the unknown bucket.

Feature 28 adds a tile endpoint, `GET /tiles/{z}/{x}/{y}.mvt` (zoom 0 to 22), which serves Mapbox Vector Tiles. The SUB_MODULES catalogue defines it as a dedicated service (`map-tiles`) with its own container, Dockerfile, port and healthcheck.

## Options considered

### Option A: Viewport GeoJSON only (Feature 24)

- **For:** already specified and implemented first; simple to debug; readable in a browser; no extra service.
- **Against:** the 2000-feature cap truncates dense viewports; payload and parsing cost grow with the number of locations in view; every pan or zoom is a new request with a new payload; clustering and simplification have to be added elsewhere.

### Option B: MVT tiles generated in a dedicated `map-tiles` service

- **For:** tiles are small, binary, and addressed by `z/x/y`, so identical requests can be cached; the client (MapLibre GL JS) styles the data itself, which keeps colours in `palette.json` on the client side; the zoom range allows different detail per zoom level; the tile service scales and fails separately from the viewport endpoint.
- **Against:** one more container to build, deploy and monitor; cached tiles go stale when new reports arrive, so invalidation has to be designed; every cache key must include the tenant, or one district could receive another district's tiles.

### Option C: MVT tiles inside the existing map service

- **For:** no new container.
- **Against:** tile generation load would scale together with the rest of the map service; it departs from the catalogue, which gives Feature 28 its own container.

### Option D: Pre-generated static tiles

Rejected. Reports and staleness change continuously, and Objective 3 requires live updates, so static tiles would be out of date as soon as they were built.

## Decision

We will serve map data as vector tiles from a dedicated `map-tiles` service (Option B). The viewport GeoJSON endpoint from Feature 24 stays available.

**To confirm** with the implementer: whether GeoJSON remains the primary path for small viewports or is kept only as a fallback and for debugging.

## Current implementation status

Evidence from the first pull request for the service (PR #154, closed on 2026-12-07 for a base-branch correction, so this describes a skeleton, not a final design):

- A FastAPI application with `/`, `/health` and `/tiles/{z}/{x}/{y}.mvt`, plus an OpenAPI specification for the tile endpoint.
- Tiles were generated with the `mapbox-vector-tile` library from **placeholder data**.
- No PostGIS connection, no Dockerfile and no tests at that stage.
- A reviewer found that `mapbox_vector_tile` was missing from `requirements.txt`, which would make every tile request return 503 after a clean install.

Update this section from the merged implementation before accepting the ADR.

## Consequences

### For developers

- Tile layers carry the same fields as the viewport features (`amount_bucket`, `road_condition`, `waste_type`, `reported_at`) so the client can apply the palette. Whether tiles carry raw buckets or palette tokens from `palette.py` is **To confirm**.
- The tile contract (layer names, attribute names, zoom range) is an interface for the frontend (Features 40 and 43) and must be versioned and documented in `docs/api/`.
- Clustering at low zoom (Feature 27) and tile generation overlap. The two features must agree on which one produces clusters. **To confirm.**
- The 2000-feature cap from the viewport endpoint has no tile equivalent yet. The behavior above a per-tile feature limit is **To confirm.**

### For operators

- A new container with its own Dockerfile, port and healthcheck, run as multiple replicas behind the gateway.
- Tile caching and invalidation must be defined: where tiles are cached, how long, and what invalidates them when a report changes or the palette version is bumped (the palette ETag is the existing mechanism for the viewport cache). **To confirm.**
- Tiles must be tenant-scoped. The tenant from the authenticated request must be part of the cache key, so a cached tile is never served to another district. **To confirm** with the Tenancy owners.

### Risks and limitations

- A cached tile may show data that is slightly out of date. The acceptable delay is not yet defined.
- Staleness greying depends on the palette TTL. If tiles are cached longer than the TTL allows, a stale report could appear fresh. Whether staleness is computed when the tile is generated or on the client is **To confirm.**

## Open questions

1. Tile layer names, attributes, and the supported zoom range.
2. Raw bucket values or palette tokens in tile properties.
3. Cache location (gateway, dedicated cache, CDN) and invalidation rule.
4. Maximum features per tile and what happens above that limit.
5. How tenant scoping is enforced in tile requests.
6. How the endpoint is tested (see `test/obj2/tile-e2e`) and which checks run in CI.

## Related

- Feature 24: viewport endpoint and cache (`feat/obj2/viewport`)
- Feature 25: palette and marker style (`services/map/style/palette.json`, ADR 0001)
- Feature 27: clustering
- Feature 23: staleness
- Feature 28 implementation: `feat/obj2/mvt-tiles`; tests: `test/obj2/tile-e2e`