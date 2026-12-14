# Road Layer and Map Legend Implementation

## Purpose

The road layer and map legend make road accessibility visible on the operations map. The layer draws each road segment over the host map, while the legend explains the line, colour, and pattern used for every road-condition category. This supports objective 2: road conditions need both a clear visual encoding and a persistent, accessible key so operators can identify whether a route is good, degraded, unpaved, or impassable.

The components render independent visual channels from the waste markers: the road casing and condition stroke communicate route accessibility, rather than waste volume.

## Design

`frontend/src/components/map/road-style.ts` loads the canonical palette from `services/map/style/palette.json` and casts it to a typed `RoadPalette`. It exports `RoadCondition`, `RoadPattern`, `RoadStyle`, `palette`, `getRoadStyle()`, and `getRoadDashArray()`.

The components do not define hex values for road rendering. They consume palette tokens instead:

- `getRoadStyle(condition)` selects a condition by `id` and throws `RangeError` if it is not configured.
- `style.stroke`, `style.width`, `style.pattern`, and `style.dash` drive the condition line.
- `palette.road_casing` supplies the casing colour, opacity, and extra width.
- `palette.defaults.legend_background`, `palette.defaults.legend_text`, and the contrast minimums supply legend appearance and validation values.
- `getRoadDashArray(style)` converts the palette's numeric dash sequence into the space-separated SVG `stroke-dasharray` format.

`frontend/src/components/map/road-layer.tsx` and `frontend/src/components/map/map-legend.tsx` both use these helpers. The legend sorts a copy of `palette.road_conditions` by ascending `order`, so changing the palette order does not require component code changes.

## Interfaces

The [OpenAPI contract](../../api/road-legend-openapi.yaml) defines two read-only endpoints:

- `GET /map/road-conditions` returns `{ viewBox, roads }`. Each `RoadPath` has a unique `id`, a `RoadCondition`, and SVG path data `d` projected into the returned `viewBox`. `RoadLayerProps` mirrors this shape: `roads`, `viewBox`, `width`, `height`, and `className`.
- `GET /map/legend` returns `defaults`, `road_conditions`, and `road_casing`. `road-style.ts` mirrors these response objects in `LegendDefaults`, `RoadStyle`, `RoadPalette`, and `RoadCasing`; `MapLegendProps` exposes only an optional `className` because the legend currently reads the local typed palette.

The frontend should pass the API's `viewBox` and `roads` directly to `RoadLayer` and use the condition identifiers as keys into `getRoadStyle()`. `/map/legend` is the API representation of the same palette that `frontend/src/components/map/road-style.ts` imports. The palette JSON remains the source of truth; the API examples in OpenAPI are illustrative rather than canonical values.

The components are currently presentational: they receive road geometry through props and import palette values locally. An HTTP fetch client, loading/error state, and API response validation are not yet wired into these components.

## Data

Impassable roads use an SVG `<pattern>` as a cross-hatch tile. `hatch_gap` controls the spacing and becomes the pattern width and height:

```text
hatchTileSize = hatch_gap * 2
```

The pattern contains two diagonal `<path>` elements: one from the bottom-left to top-right and one from the top-left to bottom-right. `hatch_width` controls the diagonal line width, and `stroke` comes from the impassable palette style. The component then draws a normal condition stroke and overlays it with `stroke="url(#<pattern-id>)"` for roads whose pattern is `cross-hatch`.

The road layer creates a collision-safe React-generated `hatchId` for each component instance. The legend similarly prefixes pattern IDs with `useId()`. React-generated IDs are needed because multiple road layers or legends may render on the same page.

## Configuration

### RoadLayer props

| Prop | Type | Default | Purpose |
|---|---|---|---|
| `roads` | `RoadPath[]` | Required | Road IDs, conditions, and SVG path data |
| `viewBox` | `string` | Required | SVG coordinate view box shared with all road path data |
| `width` | `number \| string` | `"100%"` | SVG width |
| `height` | `number \| string` | `"100%"` | SVG height |
| `className` | `string` | `undefined` | Host-provided styling hook |

### MapLegend props

| Prop | Type | Default | Purpose |
|---|---|---|---|
| `className` | `string` | `undefined` | Host-provided styling hook |

Palette settings in `services/map/style/palette.json` configure condition labels and short range labels, stroke colours and widths, solid/dashed/dotted/cross-hatch patterns, dash sequences, hatch dimensions, legend sort order, legend colours, casing appearance, and minimum contrast ratios. `road_casing.extra_width` is added to the condition stroke width.

## How to run and test it

Install the frontend dependencies and run the focused Vitest files from the repository's `frontend` package:

```bash
cd frontend
pnpm install
pnpm vitest run src/components/map/road-layer.test.tsx src/components/map/map-legend.test.tsx
```

To run both map component suites in watch mode:

```bash
cd frontend
pnpm vitest src/components/map/road-layer.test.tsx src/components/map/map-legend.test.tsx
```

The tests verify palette-derived casing, dash arrays, and colours; impassable cross-hatch rendering; palette ordering and labels; accessible SVG roles; and contrast thresholds.

## Known limitations

- The road and legend components are not yet connected to `GET /map/road-conditions` or `GET /map/legend`; API loading and error handling remain WIP.
- The frontend package manifest and Vitest/Vite configuration are not present in this workspace snapshot, so install scripts and test execution are not yet available without restoring the frontend package setup.
- Legend and road contrast ratios are checked from the palette values only in unit tests; they are not validated dynamically against external basemap imagery.
- The road layer assumes host-provided path data is already projected into the supplied SVG `viewBox`; geospatial projection/clipping and viewport data loading are outside this component.
