# ADR 0002 - Road Style & Legend v1: Consuming the Palette for Map Rendering
**Status:** Proposed (accept on merge of `feat/obj2/road-legend`)
**Date:** Week 2
**Objective:** 2 - produce a colour-coded map of waste volume and road condition
**Feature:** 26 - Road style & legend
**Author:** Nyetam Bassong Jérémie Charles (ICTU20241466)
**Supersedes:** nothing **Superseded by:** nothing
**Specification:** `docs/obj2/road-legend-openapi.yaml`
**Implementation:** `frontend/src/components/map/road-layer.tsx`, `frontend/src/components/map/map-legend.tsx`

## Context

Objective 2 combines two independent kinds of map information: waste amount
is encoded by marker fill, size, and glyph, while road condition is encoded
by line colour, width, and pattern. Those visual channels must remain
independent so a road-condition change cannot be mistaken for a change in
waste amount.

Feature 25 centralizes the Objective 2 values in the versioned
`services/map/style/palette.json` file (currently version `1.0.1`). Feature 26
must consume those tokens rather than define another set of colours or
patterns in JSX. This prevents the map and its legend from drifting apart,
allows the palette schema and contrast requirements to be reviewed in one
place, and preserves a non-colour cue for users who cannot distinguish the
road colours.

The Feature 26 `MapLegend` represents the road-condition dimension. A complete
map view that also presents waste amount must include the amount-marker
entries from the palette; this road legend does not replace that separate
legend content.

## Decision & Encoding Map

`RoadLayer` is a React SVG overlay. Its caller supplies roads with an ID,
palette condition ID, projected SVG path data, and an SVG `viewBox`; the host
MapLibre or Leaflet adapter remains responsible for geographic projection
and synchronizing the overlay with the map viewport. For each road, the layer
looks up the condition in the palette, draws a white casing underneath the
condition stroke, and adds a patterned overlay for the impassable condition.

`MapLegend` sorts the palette road entries by `order` and renders their
labels, range descriptions, and matching line samples. Both components use
the same style lookup, so the legend and map derive their line appearance
from the same data.

| Palette identifier (proposed API value) | Palette label | Stroke | Width | Line pattern | Dash array |
|---|---|---:|---:|---|---|
| `good` | Good / paved | `#1B5E20` | 3 px | Solid | None |
| `degraded` | Degraded | `#C86A00` | 3 px | Dashed | `[6, 4]` |
| `unpaved` | Unpaved / dirt track | `#6D4C41` | 3 px | Dotted | `[1, 3]` |
| `impassable` | Impassable / blocked | `#B71C1C` | 4 px | Cross-hatch overlay | None |

The casing is also palette data: `#FFFFFF` at opacity `0.9`, with
`extra_width: 3`, so its rendered width is the condition width plus 3 px.
Impassable hatching uses `hatch_width: 1` and `hatch_gap: 3`. The displayed
hex codes in this ADR document the current palette; rendering code reads
them from JSON rather than duplicating them.

## Palette lives in one version file

`frontend/src/components/map/road-style.ts` is the bridge between the JSON
palette and the components. It imports `palette.json`, defines the TypeScript
road-condition and style types, and exports:

- `getRoadStyle(condition)`, which resolves a configured road condition and
  throws a `RangeError` if no matching entry exists.
- `getRoadDashArray(style)`, which converts a configured numeric dash array
  into the SVG dash string (for example, `[6, 4]` becomes `"6 4"`).

The React components use those helpers and the imported palette's casing,
legend foreground/background, and road tokens. No road or casing hex colour
is hardcoded in either component. The TypeScript shape is a compile-time
assertion over the imported JSON; it is not, by itself, runtime validation.

The palette declares version `1.0.1`, Objective 2, and Feature 25. Its schema
requires uppercase six-digit hex values and constrains road patterns to
`solid`, `dashed`, `dotted`, or `cross-hatch`. Changes to the palette should
follow its versioning/ADR policy so a rendering change remains reviewable and
reproducible.

## Validation is part of the specifications

The Python palette reference implementation provides `Palette.legend()`,
which builds a payload containing the palette version, amount and road
dimensions, ordered entries, and accessibility/staleness notes. The road
dimension excerpt below illustrates its current values:

```json
{
  "version": "1.0.1",
  "dimensions": [
    {
      "id": "road",
      "title": "Road condition",
      "channel": "line colour + width + dash pattern",
      "entries": [
        {
          "id": "good",
          "label": "Good / paved",
          "range": "solid",
          "stroke": "#1B5E20",
          "width": 3.0,
          "pattern": "solid",
          "dash": null
        },
        {
          "id": "degraded",
          "label": "Degraded",
          "range": "dashed",
          "stroke": "#C86A00",
          "width": 3.0,
          "pattern": "dashed",
          "dash": [6, 4]
        },
        {
          "id": "unpaved",
          "label": "Unpaved / dirt track",
          "range": "dotted",
          "stroke": "#6D4C41",
          "width": 3.0,
          "pattern": "dotted",
          "dash": [1, 3]
        },
        {
          "id": "impassable",
          "label": "Impassable / blocked",
          "range": "cross-hatch overlay",
          "stroke": "#B71C1C",
          "width": 4.0,
          "pattern": "cross-hatch",
          "dash": null
        }
      ]
    }
  ]
}
```

This is a road-dimension excerpt of the Python reference payload, not a
response currently guaranteed by an HTTP endpoint. The supplied
`docs/obj2/road-legend-openapi.yaml` contains only the OpenAPI version, title,
and API version; it defines no `paths`, operations, request schemas, response
schemas, or error responses. Therefore it currently specifies no endpoint
that returns the legend. An endpoint and its complete response contract must
be added to OpenAPI before clients can rely on this payload over HTTP.

`services/map/style/palette.schema.json` describes and validates the palette
document's structure and constraints when a schema validator is run. It
requires, among other things, recognized road patterns, positive widths and
dash values, and minimum configured contrast thresholds. The current
frontend imports the JSON and asserts its TypeScript shape; it does not
invoke a runtime JSON Schema validator, nor does the current OpenAPI spec
define a response schema to validate. For a runtime API integration, validate
the palette at the data boundary and validate any API response against the
response schema added to OpenAPI before rendering it. Do not treat a
TypeScript type assertion as validation of untrusted or network-provided
data.

## Staleness & Cache coupling

The palette sets `ttl_hours` to `168` and defines staleness as
`now - reported_at > ttl_hours`, with `unknown` as the fallback amount
bucket. That bucket is labelled “Unknown / stale” and uses fill `#9E9E9E`,
opacity `0.5`, and a hollow-circle glyph. In the Python reference logic,
staleness therefore changes the waste-amount marker encoding; it does not
change a road condition to grey.

The current `RoadLayer` accepts only an ID, road condition, and projected SVG
path. It has no `reported_at`, TTL, cache, or stale-state input, and renders
road colours from `road_conditions`. Consequently, it does not currently
apply the palette TTL or render stale roads grey. If road-report freshness is
required, that behavior needs an explicit road freshness contract and
component input; it must not reuse the amount bucket's grey styling in a way
that confuses stale waste data with road accessibility.

Cache lifetime and report freshness are separate concerns. A cache may retain
palette/style data, but it must not make an old report appear current: the
report timestamp must be evaluated using the palette rule by the data or
domain layer, and the correct visual dimension must be selected before
rendering.

## Measured accessibility evidence

The palette declares `min_graphic_contrast: 3.0` and
`min_text_contrast: 4.5`. `MapLegend` applies the configured legend text
(`#1A1A1A`) and background (`#FFFFFF`); its labels and range descriptions are
visible without hover. Road conditions use both their stroke colours and
their solid/dashed/dotted/cross-hatch patterns.

Using the WCAG relative-luminance contrast-ratio calculation on the current
palette values, the legend text/background ratio is approximately `17.40:1`.
Against the palette basemap reference (`#F2F0EB`), road stroke ratios are
approximately:

| Road condition | Stroke-to-basemap contrast |
|---|---:|
| Good / paved | `6.91:1` |
| Degraded | `3.34:1` |
| Unpaved / dirt track | `6.68:1` |
| Impassable / blocked | `5.77:1` |

These current values exceed the palette's configured minimums. The
`map-legend.test.tsx` regression test calculates the ratios from the palette
and asserts the declared thresholds, so a future palette edit that lowers
these measured ratios fails that check. The palette schema constrains the
configured minimum values; it does not itself calculate the contrast ratio
between every foreground/background pair. Contrast should be re-evaluated if
the basemap, opacity, casing, or rendered background changes.

## Consequences

- Road stroke colours, widths, dash arrays, casing, labels, and hatch
  dimensions come from one versioned palette instead of diverging component
  constants.
- The map layer and road legend resolve the same style entry, reducing the
  risk of contradictory visual explanations.
- Palette-based text and graphic contrast requirements are measurable and
  guarded by a focused test against the current basemap reference.
- Palette schema constraints and the version/ADR process make style changes
  explicit and reviewable.
- An HTTP legend API is not yet available: the OpenAPI document must define
  an operation and response schema before the Python legend payload can be
  treated as an API contract.
- Runtime frontend schema validation is not yet implemented; adding it at
  the boundary is required if style data is later fetched from an API.

## Resolved weaknesses

Encoding conditions only by colour would make them harder to distinguish for
colour-blind users and in greyscale. The palette assigns degraded roads a
dashed line, unpaved roads a dotted line, and impassable roads a cross-hatch
overlay; good roads are solid. These redundant patterns keep road condition
distinguishable without relying on hue alone. The visible legend associates
each pattern with its text label.

## Alternatives considered

Defining standard CSS colours directly in the `.tsx` files was rejected. It
would create a second source of truth, allow the layer and legend to drift,
and bypass palette versioning and contrast regression checks. Importing the
shared palette keeps the styling consistent and reviewable.

Fetching all style values from an API was also considered as a runtime
distribution approach. The current OpenAPI document defines no such
operation, so this implementation imports the repository palette directly.
If an API endpoint is introduced, it should return a versioned,
schema-validated palette/legend contract and keep the client rendering
semantics aligned with the same palette rules.

## References

- `services/map/style/palette.json` (Feature 25)
- `docs/obj2/road-legend-openapi.yaml`
- `frontend/src/components/map/road-style.ts`
- `services/map/style/palette.schema.json`
- `services/map/palette.py` (`Palette.legend()` and palette validation)
