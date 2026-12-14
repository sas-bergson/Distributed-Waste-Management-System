# Road style and legend (Feature 26)

**Service:** `map` (frontend components) · **Owner (IMP):** @nyetam802 · **DOC assembly:** Asiru Abdullahi Yakubu (ICTU20261113, @eddin2005) · **Status:** draft — written from the owner's code (fork `nyetam802/Distributed-Waste-Management-System`, branch `feat/obj2/road-legend`, commit `003337e`) · **Owner review:** pending — the owner has not confirmed this page

## Purpose

Feature 26 draws road condition on the map and explains it in the legend. Road condition is the second dimension of the map: waste amount is the marker, road condition is the line. The legend shows the road dimension, so an operator reads whether a route is good, degraded, unpaved, or impassable without guessing.

## Where it fits

```mermaid
flowchart LR
  Palette[palette.json<br/>Feature 25] --> Style[road-style.ts<br/>typed RoadPalette]
  Style --> Layer[RoadLayer component]
  Style --> Legend[MapLegend component]
  Roads[road paths via props<br/>API: /map/road-conditions] --> Layer
  LegendApi[API: /map/legend] -.->|same palette, illustrative| Style
  Layer --> Map[operations map]
  Legend --> Map
```

Feature 26 depends on Feature 25 (`SUB_MODULES.md`). The components render the second visual channel: casing and condition stroke communicate route accessibility, not waste volume.

## API

From the owner's OpenAPI spec `docs/api/road-legend-openapi.yaml` (v1.0.0) in `003337e`. Embed it once it lands on this branch:

```
<swagger-ui src="../../api/road-legend-openapi.yaml"/>
```

| Method | Path | Returns |
|---|---|---|
| `GET` | `/map/road-conditions` | `{ viewBox, roads }` — each `RoadPath` has a unique `id`, a `RoadCondition`, and SVG path data `d` projected into the `viewBox` |
| `GET` | `/map/legend` | `defaults`, `road_conditions`, `road_casing` — the API representation of the same palette |

The frontend passes the API's `viewBox` and `roads` directly to `RoadLayer` and uses condition ids as keys into `getRoadStyle()`. The palette JSON remains the source of truth; the API examples are illustrative, not canonical.

Public frontend interface (`frontend/src/components/map/road-style.ts`, imports `services/map/style/palette.json` as typed `RoadPalette`):

| Export | Meaning |
|---|---|
| `RoadCondition` | `"good" \| "degraded" \| "unpaved" \| "impassable"` |
| `RoadPattern` | `"solid" \| "dashed" \| "dotted" \| "cross-hatch"` |
| `getRoadStyle(condition)` | Style for one condition; throws `RangeError` if not configured |
| `getRoadDashArray(style)` | Palette dash sequence as space-separated SVG `stroke-dasharray` |
| `palette` | Typed palette: `defaults` (legend colours, contrast minimums), `road_conditions`, `road_casing` |

### Road conditions (from `palette.json`)

| Id | Pattern | Dash |
|---|---|---|
| `good` | solid | none |
| `degraded` | dashed | `[6, 4]` |
| `unpaved` | dotted | `[1, 3]` |
| `impassable` | cross-hatch | none; SVG `<pattern>` tile, `hatch_width` 1, `hatch_gap` 3 |

## Data model

No new tables. Road condition values come from the locations service (Feature 21 road segments). The palette owns the *style* of each condition; it does not own road data. `RoadLayerProps` mirrors the API shape: `roads`, `viewBox`, `width`, `height`, `className`. `MapLegendProps` exposes only optional `className`, because the legend currently reads the local typed palette.

Cross-hatch rendering: the SVG pattern tile size is `hatch_gap * 2`; it holds two diagonal `<path>` elements, and `hatch_width` sets the diagonal line width. Each layer/legend instance gets a collision-safe React `useId()` pattern id, so multiple components can render on one page.

## Configuration

The feature needs no environment variables. All values live in `services/map/style/palette.json`:

| Setting | Value | Where |
|---|---|---|
| Road casing | stroke colour, opacity 0.9, `extra_width` 3 (added to condition width) | `road_casing` in the palette |
| Legend colours | `legend_background`, `legend_text` | `defaults` in the palette |
| Contrast floors | `min_graphic_contrast`, `min_text_contrast` | `defaults` in the palette |
| Legend order | sorted copy of `road_conditions` by ascending `order` | `map-legend.tsx` |

## Errors

| When | Behaviour |
|---|---|
| Unknown road condition id | `RangeError` from `getRoadStyle()` — never guess a style |
| Two conditions share a dash signature | Load-time `PaletteError` (palette validation, Feature 25) |
| Missing hatch tokens on `impassable` | Load-time `PaletteError` |
| OpenAPI error responses | 500 and 503 defined in `road-legend-openapi.yaml` |

## Run and test locally

From the owner's branch (`frontend/` package, Vitest):

```bash
cd frontend
pnpm install
pnpm vitest run src/components/map/road-layer.test.tsx src/components/map/map-legend.test.tsx
```

Tests cover palette-derived casing, dash arrays and colours; cross-hatch overlay for impassable roads; palette ordering and labels; accessible SVG roles; and contrast minimums. The palette gate also still applies:

```bash
python -m pip install -r services/map/requirements-dev.txt
python -m pytest services/map/tests -q
python services/map/style/palette_contrast.py
```

## Limits and known gaps

- Owner's own notes: the components are presentational. They receive road geometry through props and import palette values locally. An HTTP fetch client, loading/error state, and API response validation for `/map/road-conditions` and `/map/legend` are not yet wired in.
- The owner's snapshot lacks `services/map/style/palette.json` and the frontend package manifest/Vitest config; restore both before building or testing on that branch. On this branch the palette file exists (Feature 25).
- Contrast is checked from palette values in unit tests only, not against real basemap imagery.
- The road layer assumes host-provided path data is already projected into the SVG `viewBox`; geospatial projection, clipping, and viewport loading (Feature 24) are outside this component.
- The legend UI here is the road legend component; the full dashboard map screen is Feature 40.
- DOC deliverable for this feature: `docs/obj2/legend-guide` (not written yet). The owner's page `docs/map/reference/implementation.md` in `003337e` is the source for this page — linked here, not copied.

## Related

- Palette page: `docs/map/reference/palette.md`, "Palette loader and style tokens" (Feature 25), for the full road table and error list. The page arrives with PR #243, so it is not a link here yet.
- ADR 0001 — Palette v2.0.0: `docs/architecture/adr/0001-palette-v1.md`
- Owner code: `frontend/src/components/map/road-style.ts`, `road-layer.tsx`, `map-legend.tsx` + tests, branch `feat/obj2/road-legend` on `nyetam802/Distributed-Waste-Management-System` (`003337e`)
- DOC tutorial (Feature 25 DOC, also covers road styling): `docs/guides/palette-marker-style-tutorial.md` by @kulaban-kyle (branch `docs/obj2/Kulaban_Kyle/palette-adr`, commit `4618e18`) — linked here, not copied
- Catalogue entry: `SUB_MODULES.md`, Group 5, Feature 26 (`feat/obj2/road-legend`, PS map, depends on 25)
