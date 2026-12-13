# ADR 0002 — Vector tiles for the map endpoint

- **Status:** Proposed (accept on merge of `docs/obj2/asiru_abdullahi_yakubu/tiles-adr`)
- **Date:** 2026-12-07 (teaching week 6)
- **Objective:** 2 — produce a colour-coded map of waste volume and road condition
- **Feature:** 28 — MVT tile endpoint · **Role:** DOC · **Container:** dedicated service `map-tiles` (DS), multi-replica, stateless
- **Depends on:** Feature 24 — viewport endpoint & cache (GeoJSON) · **Feeds:** Feature 27 (clustering), Feature 40 (map view & filters)
- **Supersedes:** nothing · **Superseded by:** nothing
- **Related:** ADR 0001 (palette v2.0.0), Feature 25 (palette & marker style)
- **Specification it must satisfy:** `README.md` → *Map & Color Palette Specification*, *Key features → Mapping*
- **Diagrams:** Mermaid, rendered by GitHub from the fenced blocks below (the same tool the root `README.md` already uses for its architecture diagram)

---

## 0. How to read this document

This is the complete record for **Feature 28 (DOC role)**: what the tile endpoint must do, the order the work happens in, the commands to run, and the exact result each step must produce. It is written so a reader who has never opened the source can follow it end to end.

| Reader | Start at | You need |
|---|---|---|
| A viewer evaluating the design | §1 → §4 → §5 | Nothing but this page |
| The implementer (`feat/obj2/mvt-tiles`, IMP role) | §5 → §6 → §8 | A clone, Docker, Python 3.11+ |
| The tester (`test/obj2/tile-e2e`, TEST role) | §5 → §7 → §8 | A running stack, `curl`, `pytest` |
| A reviewer deciding accept / reject | §2 → §3 → §10 | This page and ADR 0001 |

Terminology is defined in §12. Nothing in this document requires reading source code to understand; code appears only as an illustration of an action already described in words.

---

## 1. Summary

The map must show every waste location and road segment for the current viewport. Feature 24 serves that as **GeoJSON**: readable, easy to debug, and correct — but it sends *every feature in the viewport on every pan and zoom*, as text, with full attribute payloads. At the zoom levels the operations dashboard uses, that is tens of thousands of features per request.

**Decision: serve the map as Mapbox Vector Tiles (MVT)** from a dedicated `map-tiles` service, generated inside PostGIS with `ST_AsMVTGeom` / `ST_AsMVT`, addressed as `/{z}/{x}/{y}.mvt`, cached with `ETag` + `Cache-Control`, filtered by tenant on the server, and **carrying semantic attributes rather than colours** so that styling stays in `palette.json` (ADR 0001).

Feature 24's GeoJSON endpoint stays. Tiles are an addition for dense views, not a replacement for the debug and contract-test path.

---

## 2. Context

### 2.1 What exists before this feature

| Piece | State before Feature 28 | Where |
|---|---|---|
| Waste locations with geometry | PostGIS table, GiST-indexed | Feature 21 |
| Viewport endpoint (GeoJSON) | `GET /map/viewport?bbox=…&zoom=…` | Feature 24 |
| Palette (single source of truth) | `palette.json` v2.0.0, versioned | Feature 25 / ADR 0001 |
| Tile endpoint | **does not exist** — this feature | Feature 28 |

### 2.2 The problem, stated concretely

A 1440×900 dashboard at zoom 14 over a dense district covers roughly 40–60 tiles. The equivalent GeoJSON viewport response for the same area is on the order of 10⁴ features × ~300 bytes of attribute JSON. Three consequences follow:

1. **Transport cost.** GeoJSON is text; coordinates repeat their keys on every feature. The same geometry in MVT is protobuf, quantised to integer grid units, and gzipped.
2. **Render cost.** The browser must parse the whole document before it can draw the first marker, so pan/zoom blocks on the network.
3. **Coupling of style and data.** If colours are baked into the payload, a palette change (a documented, ADR-governed event) invalidates every cached response and every client that has already drawn.

MVT addresses all three: quantised protobuf per tile, tiles fetchable independently and in parallel, and attributes that name a **bucket** rather than a colour, leaving the palette where the repo requires it to live.

### 2.3 Constraints inherited from the repository

| Constraint | Source | Consequence for this feature |
|---|---|---|
| Palette is the only place colours are defined | `README.md`, ADR 0001 | Tiles carry `amount_bucket`, never a colour value |
| Spatial queries must use a GiST index | `CONTRIBUTING.md` | `EXPLAIN` showing a sequential scan is a review blocker (§7 T12) |
| A service may not read another service's database | `CONTRIBUTING.md` | The tile query reads the map service's own schema/read model only |
| Every new service ships `Dockerfile`, `GET /healthz`, Compose block with pinned tags | `CONTRIBUTING.md` | §6 steps 1–2 |
| Multi-tenant isolation | Objective 3, Feature 17 | Tenant comes from the token, never from a query string (§3 D8) |

---

## 3. Decision

| # | Decision | Rationale | Reversible? |
|---|---|---|---|
| **D1** | Serve **MVT** (`application/vnd.mapbox-vector-tile`), gzip-encoded | Compact binary, independent per-tile fetches, native MapLibre support | Yes, endpoint path is versioned by Feature 24 remaining available |
| **D2** | Generate tiles **inside PostGIS** with `ST_AsMVTGeom` + `ST_AsMVT` | Geometry never leaves the database; one round trip; no Python geometry loop to optimise | Yes |
| **D3** | URL shape `GET /tiles/{z}/{x}/{y}.mvt` | Standard `{z}/{x}/{y}` scheme understood by every client and cache | No (public contract) |
| **D4** | Tile extent **4096**, clip buffer **64** | Extent is the de-facto standard; the buffer prevents marker clipping at tile seams | Yes, but bump the ETag scheme with it |
| **D5** | Zoom range **0–22**; geometry is stored once and **overzoomed** above z14 | Storing every zoom level multiplies storage for no visual gain | Yes |
| **D6** | Two layers: `waste`, `roads` | Matches the two dimensions the palette encodes and the two dashboard filters | Yes (additive) |
| **D7** | Tiles carry **semantic attributes** (`amount_bucket`, `road_condition`, `stale`), never colours | Palette changes stay in `palette.json` and do not invalidate tiles | No — this is the point of D7 |
| **D8** | Tenant is resolved **server-side from the token** and applied as a SQL predicate; it is never a request parameter and never leaves the service | Client-supplied tenancy is a data-leak vector (Feature 17) | No |
| **D9** | Empty tiles return **204 No Content**; every tile response carries a strong `ETag` and the single cache policy of D10 (`Cache-Control: private, max-age=60, stale-while-revalidate=300, no-transform` and `Vary: Authorization`) | 204 is cheap and unambiguous; ETag turns pan/zoom revisits into 304s | Yes |
| **D10** | The CDN (Feature 7) is **not** assumed to forward `If-None-Match`/`If-Match`; tile paths are served with `Cache-Control: private, max-age=60, stale-while-revalidate=300, no-transform` and `Vary: Authorization` until Feature 7 confirms pass-through, and ETag/304 handling stays at the gateway | Correctness of conditional requests outweighs CDN cache hits; a CDN that strips validators would silently break 304s | Yes — flip to public caching once pass-through is verified |
| **D11** | Empty tiles stay **204 No Content** (per D9); MapLibre is expected to treat 204 as an empty tile, and Feature 40 must verify this against the pinned MapLibre version before release, falling back to `200` with a zero-feature tile only on a measured failure | 204 is in the contract and saves bandwidth; the fallback keeps the endpoint working if the client rejects 204 | Yes |
| **D12** | Empty tiles get a **short** cache lifetime (`max-age=60`, inside the private policy of D10) rather than no cache or a long one | A long cache leaves a stale "nothing here" view after a report arrives; no cache wastes the repeat requests an empty area generates | Yes |
| **D13** | The validator is a **per-tile content hash** of the serialised tile bytes, measured in T11; if hashing exceeds the 200 rps budget, switch to a derived `data-version + (z,x,y)` ETag | Content hash is correct-by-construction and cheap to reason about; the derived form is the documented fallback, not the default | Yes |
| **D14** | Dashboard defaults to **zoom 12** and stores geometry detail through **z14** (overzoom above), as already implied by D5 | z12 is the operations-dashboard city view; z14 is the finest level that still pays for itself in storage and query cost | Yes, but changes the ETag scheme (see D4) |

---

## 4. System behaviour

### 4.1 Who talks to whom

```mermaid
flowchart LR
    C["Map client<br/>MapLibre GL JS"] -->|"GET /tiles/z/x/y.mvt"| GW["API Gateway<br/>auth, rate limit, tenant resolution"]
    GW -->|"internal request<br/>+ tenant header"| T["map-tiles service<br/>Feature 28"]
    T -->|"ST_TileEnvelope + ST_AsMVTGeom<br/>+ ST_AsMVT"| DB[("PostGIS<br/>waste locations, road segments")]
    T -->|"bytes + ETag + Cache-Control"| GW
    GW --> C
    C -->|"decodes layers, applies style"| S["Style layers<br/>palette.json v2.0.0<br/>Feature 25"]
```

The service never reads `palette.json`. It emits bucket names; the client resolves them to palette entries. That separation is D7, and it is the reason a palette revision does not invalidate the tile cache.

### 4.2 One request, step by step

```mermaid
sequenceDiagram
    autonumber
    participant C as Map client
    participant G as API gateway
    participant T as map-tiles
    participant D as PostGIS

    C->>G: GET /tiles/14/8531/6123.mvt with Bearer token
    G->>G: verify token, resolve tenant_id
    G->>T: forward request, attach tenant_id header
    T->>T: validate z, x, y against tile bounds
    alt coordinates invalid
        T-->>C: 400 problem+json naming the bad parameter
    else coordinates valid
        T->>D: SELECT ST_AsMVT over tenant-filtered rows in tile envelope
        D-->>T: bytea, possibly empty
        alt no features in tile
            T-->>C: 204 No Content
        else features present
            T-->>C: 200 tile, ETag, Cache-Control
        end
    end
    C->>G: repeat the same tile with If-None-Match
    G->>T: forward conditional request
    T-->>C: 304 Not Modified, no body
```

### 4.3 The tile pyramid

```mermaid
flowchart TD
    Z0["z=0<br/>1 tile, whole world"] --> Z6["z=6<br/>64 x 64 tiles, region"]
    Z6 --> Z10["z=10<br/>city extent"]
    Z10 --> Z14["z=14<br/>street extent<br/>maximum stored detail"]
    Z14 --> Z22["z=15 to 22<br/>overzoom of z=14 geometry<br/>no extra storage"]
```

Zoom `z` splits the world into `2^z × 2^z` tiles; tile `(z, x, y)` with `0 ≤ x,y < 2^z` covers a fixed longitude/latitude rectangle. Above z14 the service answers from z14 geometry, so a client that zooms further in sees the same shapes scaled — acceptable for point markers and road lines, and the reason D5 costs no storage.

### 4.4 From a database row to a drawn marker

```mermaid
flowchart LR
    A["waste row<br/>geometry + attributes"] --> B["ST_TileEnvelope<br/>tile bbox in map units"]
    B --> C["ST_AsMVTGeom<br/>extent 4096, buffer 64"]
    C --> D["ST_AsMVT<br/>protobuf + gzip"]
    D --> E["client decodes<br/>layer waste"]
    E --> F["style layer maps<br/>amount_bucket to palette entry"]
    F --> G["marker drawn<br/>fill, size, glyph"]
```

### 4.5 Everything that can go wrong

```mermaid
flowchart TD
    R["tile request arrives"] --> V{"z in 0 to 22 and<br/>x, y in 0 to 2^z minus 1 ?"}
    V -- no --> E400["400 problem+json"]
    V -- yes --> AUTH{"token valid and<br/>tenant resolved ?"}
    AUTH -- no --> E401["401 unauthorized"]
    AUTH -- yes --> Q["query clipped to tenant and tile envelope"]
    Q --> EMPTY{"any features ?"}
    EMPTY -- no --> E204["204 No Content"]
    EMPTY -- yes --> COND{"If-None-Match<br/>matches current ETag ?"}
    COND -- yes --> E304["304 Not Modified"]
    COND -- no --> E200["200 tile + ETag"]
```

---

## 5. Interface contract

### 5.1 Endpoint

| Aspect | Value |
|---|---|
| Method and path | `GET /tiles/{z}/{x}/{y}.mvt` |
| Path parameters | `z` integer `0–22`; `x`, `y` integers with `0 ≤ x,y < 2^z` |
| Optional query | `layers=waste,roads` — subset of layers to return; default both |
| Authentication | Bearer token, verified by the gateway; tenant derived from it |
| Success body | MVT protobuf, gzip-encoded |

### 5.2 Responses

| Status | When | Body | Headers that must be present |
|---|---|---|---|
| `200` | tile contains at least one feature | MVT (gzip) | `Content-Type: application/vnd.mapbox-vector-tile`, `Content-Encoding: gzip`, `ETag`, `Cache-Control` |
| `204` | tile is entirely empty for this tenant | none | `Cache-Control`, `ETag` of the empty tile |
| `304` | client sent `If-None-Match` equal to the current `ETag` | none | `ETag`, `Cache-Control` |
| `400` | `z`, `x` or `y` outside the allowed ranges, or `layers` names an unknown layer | `application/problem+json` naming the offending parameter | — |
| `401` | missing or invalid token | `application/problem+json` | `WWW-Authenticate` |
| `429` | rate limit exceeded at the gateway | `application/problem+json` | `Retry-After` |
| `503` | database unavailable | `application/problem+json` | `Retry-After` |

All three success rows carry the same cache policy: `Cache-Control: private, max-age=60, stale-while-revalidate=300, no-transform` and `Vary: Authorization` (D10). A tile is built for one tenant, so `private` is required and `public` must never appear until Feature 7 proves tenant-aware caching.

Status codes are the contract: the tester asserts them literally (§7), and a change to any of them is reviewable on this page alone.

### 5.3 Layer and attribute schema

Both layers are returned with `extent = 4096`. Attribute names are `snake_case` and are part of the contract.

**Layer `waste`** — one feature per waste location whose geometry intersects the buffered tile.

| Attribute | Type | Meaning | Allowed values |
|---|---|---|---|
| `waste_id` | integer | stable identifier from Feature 21 | positive integer |
| `amount_bucket` | string | waste-volume class, the first palette dimension | `empty`, `low`, `moderate`, `high`, `overflow`, `unknown` |
| `road_condition` | string | accessibility of the serving road, the second dimension | `good`, `degraded`, `unpaved`, `impassable` |
| `waste_type` | string | free-text category from the report | short string |
| `reported_at` | integer | Unix epoch seconds of the report | positive integer |
| `stale` | boolean | report older than the configured TTL | `true` / `false` |
| `request_state` | string | latest SPF request state, when one exists | `none`, `requested`, `assigned`, `in_progress`, `collected`, `rejected`, `cancelled` |

**Layer `roads`** — one feature per road segment intersecting the tile.

| Attribute | Type | Meaning | Allowed values |
|---|---|---|---|
| `road_id` | integer | stable identifier | positive integer |
| `road_condition` | string | same vocabulary as on `waste` | `good`, `degraded`, `unpaved`, `impassable` |
| `name` | string | road name where known | short string, possibly empty |

There is deliberately **no colour attribute**, no hex string, and no tenant identifier in the payload. Colours are resolved by the client's style layer from `palette.json` (ADR 0001); the tenant is enforced in SQL and never serialised.

### 5.4 How a bucket becomes a colour

| `amount_bucket` in the tile | Palette entry the client resolves | Redundant encoding required by `README.md` |
|---|---|---|
| `empty` | palette entry for the empty/clear bucket | marker size plus glyph, not colour alone |
| `low` | palette entry for the low bucket | marker size plus glyph |
| `moderate` | palette entry for the moderate bucket | marker size plus glyph |
| `high` | palette entry for the high bucket | marker size plus glyph |
| `overflow` | palette entry for overflow/flagged | marker size plus glyph |
| `unknown` | palette entry for unknown/stale, rendered muted | marker size plus glyph |

Road condition is encoded on a different visual channel (line pattern plus colour) for the same accessibility reason. This table names palette **entries**, never colour values: the values themselves exist only in `palette.json`, which is the repository rule and the reason D7 exists.

### 5.5 Request and response example

```http
GET /tiles/14/8531/6123.mvt HTTP/1.1
Authorization: Bearer <token>
Accept-Encoding: gzip
```

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.mapbox-vector-tile
Content-Encoding: gzip
ETag: "t14-8531-6123-v42"
Cache-Control: private, max-age=60, stale-while-revalidate=300, no-transform
Vary: Authorization
```

The `ETag` shown is illustrative; §6 step 6 fixes its shape. An empty-tile validator also covers the tenant and the requested layers, so two tenants never share one. Decoded, the tile contains the layers and attributes of §5.3 and nothing else.

---

## 6. Actions to perform

Each step lists the action, the command that performs it, and the result that proves it worked. Steps 1–8 are the implementer's work; step 9 belongs to the tester; step 10 to this document's owner.

### Step 1 — Create the service skeleton

```bash
mkdir -p services/map-tiles/app
```

Required files: `Dockerfile` (pinned base image), `app/main.py` exposing `GET /healthz`, `requirements.txt` with pinned versions.

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8087/healthz
```

**Expected:** `200`. A `000` or `Connection refused` here means the container is not up yet — check `docker compose logs map-tiles` before continuing.

### Step 2 — Register the service in Compose

Add a `map-tiles` block to `docker-compose.yml` with a pinned image tag, the PostGIS dependency, and the healthcheck from step 1.

```bash
docker compose up -d map-tiles
docker compose ps map-tiles
```

**Expected:** state `Up (healthy)` within the start period. `Up (health: starting)` after the period has elapsed is a failure of the healthcheck wiring, not of this step's intent.

### Step 3 — Confirm the spatial index exists

The tile query must be index-backed. Confirm the GiST index from Feature 21 before writing the query:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename IN ('waste_locations', 'road_segments')
  AND indexdef ILIKE '%gist%';
```

**Expected:** at least one row per table, each naming the geometry column. No rows means the query in step 4 will sequentially scan — stop and fix the schema first.

### Step 4 — Write the tile query

The query clips to the tile envelope, quantises to the 4096 grid, filters by tenant, and aggregates to protobuf:

```sql
SELECT ST_AsMVT(t, 'waste', 4096, 'geom') FROM (
  SELECT
    w.id                      AS waste_id,
    w.amount_bucket,
    w.road_condition,
    w.waste_type,
    extract(epoch FROM w.reported_at)::bigint AS reported_at,
    (w.reported_at < now() - interval '7 days') AS stale,
    ST_AsMVTGeom(
      ST_Transform(w.geom, 3857),
      ST_TileEnvelope(:z, :x, :y),
      4096,
      64,
      true
    ) AS geom
  FROM waste_locations w
  WHERE w.tenant_id = :tenant_id
    AND ST_Intersects(
      w.geom,
      ST_Transform(ST_TileEnvelope(:z, :x, :y), 4326)
    )
) AS t
WHERE t.geom IS NOT NULL;
```

The `ST_Intersects` predicate is what the index answers; the `ST_AsMVTGeom` call is what clipped geometry needs. Dropping the predicate in favour of filtering after transformation is the classic mistake that turns this into a full scan.

**Expected:** on a seeded database, the statement returns one non-null `bytea` row for a populated tile. Feed it a known-empty ocean tile and it returns a null/zero-length result — that is the 204 path, not an error.

### Step 5 — Implement the route

Three responsibilities, in order: validate `z/x/y`, call the query with the tenant from the request context, translate the result into §5.2's response table.

```bash
curl -s -o /tmp/tile.mvt -D /tmp/tile.headers \
  -H "Authorization: Bearer $TOKEN" \
  "http://127.0.0.1:8087/tiles/14/8531/6123.mvt"
head -1 /tmp/tile.headers
```

**Expected:** `HTTP/1.1 200 OK` with a non-empty `/tmp/tile.mvt`. An empty file with a 200 means the query returned nothing and the 204 branch was not implemented.

### Step 6 — Add caching and validators

Set `ETag` from a stable function of the tile contents (content hash, or tile coordinates plus a data version counter), and emit `Cache-Control: private, max-age=60, stale-while-revalidate=300, no-transform` with `Vary: Authorization` per D10. The validator for an empty tile includes the tenant and the normalised layer selection. Honour `If-None-Match`.

```bash
ETAG=$(grep -i '^etag:' /tmp/tile.headers | cut -d' ' -f2- | tr -d '\r')
curl -s -o /dev/null -D- -H "Authorization: Bearer $TOKEN" \
  -H "If-None-Match: $ETAG" \
  "http://127.0.0.1:8087/tiles/14/8531/6123.mvt" | head -1
```

**Expected:** `HTTP/1.1 304 Not Modified`. A second `200` with identical bytes means the validator is ignored.

### Step 7 — Enforce tenancy in SQL

The tenant predicate belongs in the query of step 4 and nowhere else. Confirm it by requesting the same tile as two tenants whose data differs.

```bash
for t in "$TOKEN_A" "$TOKEN_B"; do
  curl -s -o /tmp/t-$RANDOM.mvt -w '%{http_code} %{size_download}\n' \
    -H "Authorization: Bearer $t" \
    "http://127.0.0.1:8087/tiles/14/8531/6123.mvt"
done
```

**Expected:** two responses whose byte sizes differ in proportion to the seeded difference in tenant data, and no response containing another tenant's rows. Identical sizes for tenants seeded differently is a leak indicator — treat it as a failure, not a coincidence.

### Step 8 — Instrument the endpoint

Emit request counters by `status` (never by `x`/`y`, which explodes cardinality) and a request-duration histogram.

```bash
curl -s http://127.0.0.1:8087/metrics | grep -c 'tile_request'
```

**Expected:** a non-zero count after the requests of steps 5–7, with labels naming the status class only.

### Step 9 — Hand the contract to the tester

The TEST module (`test/obj2/tile-e2e`) codifies §7 as an automated suite. This step is complete when the suite runs green against the implementation and each case in §7 is present.

### Step 10 — Update this record

If implementation departs from any decision in §3 or any row of §5, amend this document in the same pull request that departs from it. An undocumented deviation is a review blocker.

---

## 7. Test plan and expected outcomes

Each case states the command and the literal expected result, so a reviewer can run it without reading the suite. `$BASE` is the service base URL; `$TOKEN` a token for a seeded tenant.

| ID | Level | Command | Expected outcome |
|---|---|---|---|
| **T01** | contract | `curl -sS -D- -o /tmp/t.mvt -H "Authorization: Bearer $TOKEN" "$BASE/tiles/14/8531/6123.mvt"` | `200`; `content-type: application/vnd.mapbox-vector-tile`; `content-encoding: gzip`; `etag` and `cache-control` present |
| **T02** | decoding | decode `/tmp/t.mvt` with `mapbox_vector_tile.decode` | a dict containing layers `waste` and `roads`; `waste` has `extent 4096` and at least one feature |
| **T03** | attribute contract | assert every `waste` feature against §5.3 | `amount_bucket` in the six allowed values; `stale` is boolean; `reported_at` is integer; no key outside the schema table |
| **T04** | empty tile | request a tile over an area with no seeded features | `204`, `Content-Length: 0`, `cache-control` present |
| **T05** | bounds | request `/tiles/23/0/0.mvt` and `/tiles/14/999999/0.mvt` | `400` for both, `application/problem+json`, message names the offending parameter |
| **T06** | conditional | repeat T01 with the returned `If-None-Match` | `304`, empty body, same `etag` |
| **T07** | isolation | repeat T01 with another tenant's token | `200`; byte size and feature count match that tenant's seed, not the first tenant's |
| **T08** | auth | request T01 without a token | `401` with `www-authenticate` |
| **T09** | overzoom | request `z=20` over a seeded point | `200`; the point decodes inside the tile, geometry derived from stored z14 detail |
| **T10** | layers filter | request with `?layers=roads` | `200`; decode contains only `roads` |
| **T11** | performance | sustained load of 200 requests/second on one tile | p95 under 150 ms; cache-hit ratio rises once the same tile repeats |
| **T12** | query plan | `EXPLAIN (ANALYZE, BUFFERS)` on the step-4 SQL | an index scan on the GiST geometry index; no sequential scan on `waste_locations` |

Failure interpretations worth recording, because they recur:

- `200` with a zero-length body instead of `204` — the empty branch is missing, not a data problem.
- `200` on T05 — validation runs after the query, so a malformed tile still hits the database.
- Identical byte sizes across tenants on T07 — the tenant predicate is absent or applied client-side.
- p95 far above target with a fast `EXPLAIN` — gzip or serialisation is the bottleneck, not the database.

---

## 8. Definition of done

- [ ] `GET /tiles/{z}/{x}/{y}.mvt` implemented with the response table of §5.2
- [ ] Both layers and every attribute of §5.3 present and named exactly as specified
- [ ] No colour value, tenant identifier or extra attribute in the payload
- [ ] `ETag`, the private `Cache-Control` policy and `Vary: Authorization` emitted; `304` served on a matching validator
- [ ] Tenant predicate inside the SQL; `EXPLAIN` shows the GiST index in use
- [ ] `Dockerfile`, `GET /healthz`, Compose block with pinned tags
- [ ] Test suite `test/obj2/tile-e2e` covering T01–T12 and green
- [ ] This document amended to match whatever was actually built
- [ ] Pull request states *Objective(s): 2* and links this ADR

Evidence to attach to the pull request: the T01 header dump, the T12 `EXPLAIN` output, and the suite summary line.

---

## 9. Consequences

### Positive

- Viewport cost scales with tile count and feature density, not with total features in the area.
- Tiles are independently cacheable client-side, server-side and at the CDN, so a repeat pan is often free.
- Palette revisions do not invalidate tiles, because styling is client-side and attribute-driven (D7).
- Road segments and waste points arrive as separate layers, which is exactly the split Feature 40's filters need.
- Geometry never leaves PostGIS for serialisation work, keeping the service stateless and cheap to replicate.

### Negative

- Two map endpoints to maintain: GeoJSON for debugging and contract tests, MVT for rendering.
- A tile query is harder to read than a viewport query; the buffer/extent parameters are invisible at the API and explain most "my marker is clipped" reports.
- Client-side styles must stay in step with the attribute vocabulary; adding an `amount_bucket` value is a coordinated change across service, palette and style.
- Overzoom above z14 means shapes, not more detail — acceptable for markers and road lines, not for parcel-level rendering.

### Neutral

- The `{z}/{x}/{y}` scheme is a standard, so clients and caches need no bespoke logic.
- 204 for empty tiles is a choice: 200-with-empty-body also works and some proxies handle it more kindly.
- MVT is a specification with several implementations; nothing here depends on Mapbox's own tooling.

---

## 10. Alternatives considered

### GeoJSON viewport responses (Feature 24)

Already implemented and correct. It sends full JSON for every feature in the viewport on every request, unquantised and mostly repetitive, and the client cannot render until the whole document parses. Kept for debug and contract testing; rejected as the dense-view path.

### Raster tile rendering

Server-side rendering to PNG removes all styling from the client and puts it behind a second cache key, but bakes the palette into pixels: a palette change would invalidate the whole raster cache and the legend would have to be rendered separately. It also forecloses client-side filtering and clustering, which Features 27 and 40 require. Rejected.

### Client-side rendering from raw features

Downloading all features once and clustering in the browser works at small scale and is the simplest to build, but it makes first paint proportional to the entire dataset rather than to the viewport, and memory grows without bound as reports accumulate. Rejected as the primary path.

### One merged layer instead of two

A single layer with both dimensions as attributes would halve the payload headers but force a single style layer to branch on feature kind, complicating the legend and the Feature 40 filters. Rejected in favour of the explicit `waste` / `roads` split (D6).

---

## 11. Open questions (resolved)

All five questions raised in the first draft are now resolved and recorded as
decisions D10–D14 in §3. They are listed here for traceability, with the
resolution and the remaining dependency noted.

| # | Original question | Resolution | Dependency still open |
|---|---|---|---|
| D10 | Does the CDN forward `If-None-Match` unchanged? | Assume it does **not**; keep validators at the gateway and serve `private, max-age=60, stale-while-revalidate=300, no-transform` with `Vary: Authorization` until Feature 7 confirms pass-through (D10) | Feature 7 (CDN) owner confirms pass-through; if yes, flip to public caching |
| D11 | Is `204` acceptable to the pinned MapLibre? | Keep 204 as canonical (D11); Feature 40 verifies against the pinned version, fallback to empty `200` only on a measured failure | Feature 40 integration test |
| D12 | Should empty tiles be cached, and for how long? | Short `max-age=60` (D12), inside the private policy of D10 | None — implementer applies D10 + D12 together |
| D13 | Content hash vs. data-version ETag at 200 rps? | Content hash by default, derived ETag as the measured fallback (D13) | T11 measurement |
| D14 | Dashboard default zoom and z15+ detail? | Default zoom 12, stored detail through z14 (D14) | Feature 40 confirms the default view |

No open questions remain in this ADR. Any future question must be raised as a
new ADR or an amendment to this one, not added to this list.

---

## 12. Glossary and references

| Term | Meaning |
|---|---|
| **MVT** | Mapbox Vector Tile: a protobuf encoding of geometry and attributes, split by tile and layer, with coordinates quantised to an integer grid |
| **Tile `(z, x, y)`** | One cell of the zoom-`z` grid, where `z` splits the world into `2^z × 2^z` cells |
| **Extent** | The integer grid size a tile's coordinates are quantised into; 4096 here |
| **Buffer** | Extra map units rendered beyond the tile edge so features crossing a seam are not clipped |
| **Overzoom** | Serving zoom levels finer than the stored data by scaling existing geometry |
| **`amount_bucket`** | The coarse waste-volume class that drives the first palette dimension |
| **`road_condition`** | The accessibility class that drives the second palette dimension |
| **Tenant** | The municipality or district whose data a token is allowed to see |
| **ETag / 304** | Validator and "not modified" response that let a repeat request skip the body |
| **GiST** | The index family PostGIS uses for spatial predicates such as `ST_Intersects` |

References:

- `README.md` — *Map & Color Palette Specification*, *Key features → Mapping*, *Architecture Overview* (the diagrams above follow the same Mermaid convention as the root README)
- `CONTRIBUTING.md` — *Testing Requirements*, *Definition of Done*, spatial-index requirement, service packaging requirements
- `SUB_MODULES.md` — Feature 28, roles IMP / TEST / DOC, branch `docs/obj2/tiles-adr`
- ADR 0001 — palette v2.0.0, the source of every colour this endpoint deliberately does not send
- Feature 24 — viewport endpoint, the GeoJSON counterpart this endpoint complements
