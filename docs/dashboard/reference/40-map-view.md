# Map view and filters (Feature 40)

**Service:** `frontend/dashboard` · **Owner (IMP):** Mballa Mama Danielle Alexandra (@Alexandra-mama), with DJOG André (@Djoanddjo) · **Status:** draft (code in review) · **Last updated:** 2026-12-14

!!! info "Status: draft"
    The code is in `frontend/dashboard/src/features/map/`, in the same pull request as this
    page. Feature 24 (viewport endpoint) and Feature 25 (palette) are not merged yet, so the
    map is built against their published contracts
    ([PR #153](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/153),
    [PR #243](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/243))
    and against mocks. Sections marked *proposed* are open for review by the TEST and DOC
    roles of Feature 40.

## Purpose

The map view is the operator's main screen in the dashboard. It shows the waste locations
of the current viewport, coloured and shaped by amount, with road conditions and a legend,
and lets the operator narrow the view with filters. Selecting a location opens its details,
where the SPF queue of Feature 41 takes over.

The page brings together the two Feature 40 implementations: the React + MapLibre map built
against the contracts, and the ideas of the first prototype by @Djoanddjo
([PR #335](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/335)):
the list of locations under the map, the counters, the street base map and the
"no result" message.

![Feature 40 map view in French, with fixture data: filters and legend on the left, map of Yaoundé districts with markers, details of one location, list of locations under the map](img/40-map-view.jpg)

*Fixture data (`pnpm dev:mock`), French interface, district outlines base map.*

## Where it fits

```mermaid
flowchart LR
    subgraph Browser["frontend/dashboard"]
        M["Map view<br/>(Feature 40)"]
        F["Filter bar"]
        L["Legend"]
        S[("Shared store<br/>(with Feature 41)")]
        F --> M
        M <--> S
        L --- M
    end
    M -->|"GET /v1/viewport"| GW["Gateway"]
    GW --> MAP["map service (F24)"]
    P["palette.json (F25)"] -. "build time" .-> M
    P -. "build time" .-> L
```

- **Reads:** waste locations for the visible bounding box, from the map service through the
  gateway. The dashboard never sends a tenant id: the gateway takes it from the access token.
- **Writes:** nothing. Requesting the SPF from a location belongs to Feature 41.
- **Styles:** colours, sizes, glyphs and road patterns come from
  `services/map/style/palette.json`. Components never contain hex values.
- **Shared with Feature 41:** the selected location and the request state of each location
  live in one store, so a click on the map selects the queue row, and the reverse.

## API

### Endpoints used

| Call | Contract | Purpose |
|---|---|---|
| `GET /v1/viewport` | Feature 24, [PR #153](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/153) (`docs/api/map.openapi.yaml`) | Waste locations inside the visible box, as GeoJSON |
| `services/map/style/palette.json` | Feature 25, [PR #243](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/243) | Marker and road styles, legend labels |

The OpenAPI file will be embedded here with the Swagger UI tag once PR #153 is merged, so
that the link resolves in the strict build.

### How the map calls the viewport endpoint

| Rule | Value |
|---|---|
| Query parameters | `min_lon`, `min_lat`, `max_lon`, `max_lat` (required), `zoom` (integer 0–22) |
| When | After `moveend` / `zoomend`, debounced by 200 ms |
| Overlapping calls | A new call cancels the previous one; only the latest answer is drawn |
| Box crossing the antimeridian | Not sent (the endpoint answers 422); not expected for a district map |
| `X-Truncated: true` | The map shows a banner asking the operator to zoom in |
| Empty collection | A normal answer: the map shows the empty state, not an error |

Each feature carries `id`, `amount_bucket`, `waste_type`, `road_condition` and
`reported_at` in its `properties`.

## Rendering

| Element | Rule |
|---|---|
| Marker | Fill colour, outline, size and glyph of its `amount_bucket`, from the palette, so the amount reads without colour |
| Stale location | `unknown` style (grey, hollow) when `reported_at` is older than the palette TTL (168 h) or missing |
| Road condition | Line colour, width and dash pattern of its `road_condition`, from the palette |
| Legend | Always visible; one row per amount bucket and per road condition, with glyph and pattern |
| Clustering | *Proposed:* client-side clustering of the GeoJSON source at low zoom until Feature 27 publishes its contract |
| Selection | Clicking a marker, or a row of the list, selects the location and opens the location detail drawer; a row also brings the location into view |
| Base map | Street map from [OpenFreeMap](https://openfreemap.org) (OpenStreetMap data, no key, no `Referer` needed, so it also works when the page is opened from a file), with the district borders drawn on top. The **Street map / Districts only** button switches to district outlines only. If the street map cannot load (offline), the map falls back to the outlines and says so |
| Language | French and English, with the **FR / EN** switch in the header. The first choice follows the browser language; the choice is kept in the browser (`localStorage`, key `dwms.lang`). Palette labels are translated by id, so `palette.json` stays the single source of colours and shapes |
| Location list | Under the map: the filtered locations, most urgent first (overflow, high, … stale last), then most recent; at most 300 rows |
| Counters | Shown, high or overflow, and stale locations, for the current filters |

## Filters (proposed)

The viewport endpoint has no filter parameters, so filters are applied in the browser to the
features of the current viewport.

| Filter | Values | Default |
|---|---|---|
| Amount bucket | Toggle each of `empty`, `low`, `moderate`, `high`, `overflow`, `unknown` | All shown |
| Road condition | Toggle each of `good`, `degraded`, `unpaved`, `impassable` | All shown |
| Waste type | One `waste_type`, or any | Any |
| Request state | No request, `REQUESTED`, `IN_PROGRESS` (includes `ASSIGNED`), `COLLECTED`, or any | Any |
| Report age | Last report within 24 h, 72 h or 7 days, or any | Any |
| Search | Text matched against the location id | Empty |

- Filters combine with AND.
- Moving the map keeps the active filters; the new viewport is filtered the same way.
- **Reset** restores the defaults above.
- A counter shows how many locations are visible out of those in the viewport.

## UI states

| State | What the operator sees |
|---|---|
| Loading | The previous markers stay; a small loading indicator shows over the map |
| Empty | A message saying there is no waste location in this area |
| No match | The list says no location matches the filters |
| Street map unavailable | A message says the map shows district outlines only |
| Error | A message with a **Retry** button; the previous markers stay greyed out |
| Truncated | A banner asking to zoom in to see every location |

## Test ids (proposed)

These `data-testid` values are offered as the contract for the Feature 40 E2E suite
([PR #308](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/308)).
Changes are agreed with the TEST role before the code changes.

| `data-testid` | Element |
|---|---|
| `map-view` | Map container |
| `map-marker-<location id>` | One marker |
| `map-legend` | Legend |
| `filter-bucket-<bucket id>` | Toggle for one amount bucket |
| `filter-road-<road id>` | Toggle for one road condition |
| `filter-waste-type` | Waste type select |
| `filter-request` | Request state select |
| `filter-age` | Report age select |
| `map-search` | Search box |
| `filter-reset` | Reset button |
| `map-count` | Visible / total counter |
| `map-state-loading`, `map-state-empty`, `map-state-error`, `map-truncated` | UI states above |
| `location-detail-drawer` | Details of the selected location |
| `location-list`, `location-row-<location id>` | List under the map, one row |
| `summary-shown`, `summary-urgent`, `summary-stale` | Counters |
| `map-state-no-match` | Filters hide every location |
| `map-basemap-toggle` | Street map / Districts only |
| `map-street-unavailable` | Street map could not load |
| `lang-fr`, `lang-en` | Language switch |

## Data model

N/A: the dashboard owns no table and publishes no event. It keeps the current viewport,
filters and selection in browser memory only.

## Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `VITE_API_BASE_URL` | no | same origin | Gateway address used for API calls |
| `VITE_USE_MOCK` | no | `false` | `true` serves fixture data instead of calling the gateway (development and E2E tests); `pnpm dev:mock` sets it |
| `VITE_MAP_STYLE_URL` | no | OpenFreeMap Positron | MapLibre style used for the street map |
| `VITE_STREET_MAP` | no | `true` | `false` starts on district outlines only |
| `VITE_DASHBOARD_PORT` | no | `3000` | Port of the development server |

## Errors

| Answer | What the map does |
|---|---|
| `422` from `/v1/viewport` | Treated as a bug in the request: error state, logged to the console |
| `503` from `/v1/viewport` | Error state with **Retry** |
| `401` | Sends the operator back to sign in |
| Network failure or timeout | Error state with **Retry** |

## Run and test locally

Node.js 20 or later and pnpm are needed.

```bash
cd frontend/dashboard
pnpm install
pnpm dev:mock        # fixture data, http://localhost:3000
pnpm dev             # real gateway: set VITE_API_BASE_URL first if it is not on the same origin
pnpm test            # unit tests (Vitest): 23 tests
pnpm lint && pnpm typecheck && pnpm build
```

| Test file | What it checks |
|---|---|
| `src/api/viewport.test.ts` | Query parameters of the contract, GeoJSON reading, stale rule, `X-Truncated`, HTTP and network errors |
| `src/features/map/filters.test.ts` | Each filter, AND combination, request-state grouping |
| `src/features/map/Legend.test.tsx` | Every legend entry, distinct shapes and lines without colour, colours from the palette file |
| `src/features/map/LocationList.test.tsx` | Urgency order, report age, counters, row pick, no-match message |
| `src/i18n/i18n.test.tsx` | Every English text has a French one, the switch changes the interface and is remembered |
| `src/features/map/MapView.test.tsx` | Count, filtering, details drawer, list selection, empty, truncated, error and retry |

## Limits and known gaps

- Filters run in the browser on one viewport (at most 2000 features, the endpoint's cap).
  Server-side filters would need a change to the Feature 24 contract.
- Clustering waits for the Feature 27 contract; at city zoom, close markers overlap.
- Until PR #243 is merged, the palette is read from `src/palette/palette.snapshot.json`, a copy of v2.0.0. The build switches to `services/map/style/palette.json` as soon as that file exists.
- `tile.openstreetmap.org` is not used: it refuses requests without a `Referer` (403 "Access blocked"), as happens for a page opened from a file. OpenFreeMap is free and needs no key; a deployment with heavy traffic can still point `VITE_MAP_STYLE_URL` to its own tile service.
- Search matches the location id only: the viewport contract has no name or address.
- The user guide in [PR #332](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/332)
  names the viewport parameters `minLng`/`maxLng`; the contract uses `min_lon`/`max_lon`.
  To align with the DOC role.
- The split of the work between the two IMP students is agreed in the claim Discussion.

## Related

- Contract: `docs/api/map.openapi.yaml` (Feature 24, PR #153)
- Palette: `services/map/style/palette.json` (Feature 25, PR #243)
- E2E test plan: PR #308 · User guide: PR #332 · Feature 41 queue: PR #296
- [Documentation contribution policy](../../CONTRIBUTING-docs.md)
