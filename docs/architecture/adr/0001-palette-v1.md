# ADR 0001 — Palette v2.0.0: two dimensions, redundant encoding

- **Status:** Proposed (accept on merge of `feat/obj2/palette`)
- **Date:** Week 1
- **Objective:** 2 — produce a colour-coded map of waste volume and road condition
- **Feature:** 25 — Palette & marker style
- **Author:** Asiru Abdullahi Yakubu (ICTU20261113)
- **Supersedes:** nothing · **Superseded by:** nothing
- **Specification:** `README.md` → *Map & Color Palette Specification*
- **Implementation:** `services/map/style/palette.json`, `services/map/palette.py`

## Context

Objective 2 requires one map to carry two independent facts about every waste
location: **how much waste** is there, and **how reachable** the road serving it
is. Both are categorical, both are safety-relevant to dispatch, and both must be
readable at a glance by an operator who is not looking at a legend tooltip.

The naive encoding — one colour ramp — cannot work. Two facts encoded in one
colour channel force a total ordering between unrelated quantities: is "High
waste on a good road" more or less urgent than "Low waste on an impassable
road"? There is no honest answer, and an operator who has to invent one will
misread the map. The specification therefore assigns each dimension to its own
visual channel.

Two further constraints come from the capstone brief rather than from
cartography:

1. The map must remain readable for colour-vision-deficient users and in
   greyscale print. Roughly 8 % of men have a red–green deficiency, and a
   capstone report is routinely printed in black and white.
2. A colour that says "overflow" must not stay on the map forever. Stale data
   presented confidently is worse than no data.

## Decision

### Encoding map

| Fact | Primary channel | Redundant channels |
| --- | --- | --- |
| Waste amount (6 buckets) | marker **fill** colour | marker **size** (monotone ramp) + marker **glyph** (unique per bucket) |
| Road condition (4 states) | line **stroke** colour | line **width** + **dash pattern** (solid / dashed / dotted / cross-hatch) |
| Data freshness | desaturation + 50 % opacity of the `unknown` bucket | `unknown` bucket also has its own hollow glyph |

The two dimensions never share a channel: amount is always fill, condition is
always stroke. A single marker can therefore show "overflow on an impassable
road" without either fact being sacrificed.

### Palette lives in one versioned file

`services/map/style/palette.json` holds every colour, size, glyph, width, dash
array and opacity the map renders, plus the staleness TTL and the reference
basemap. `version` is semver:

- **PATCH** — label or metadata corrections only.
- **MINOR** — a bucket boundary or TTL change that does not recolour anything.
- **MAJOR** — any colour, glyph, size or pattern change, or a rename of a
  bucket or road-condition `id` (consumers key on those strings). Requires an
  ADR.

The viewport ETag is derived from the palette's **content**, not from `version`:
`Palette.etag` hashes the parsed document and returns
`W/"dwms-palette-<16 hex digits>"`. A content edit that forgot to bump the version
therefore still invalidates every cache, because the bytes behind the validator
moved — the guarantee is structural rather than a check someone has to remember.
`version` stays the published semver that style tokens and the legend report; it no
longer decides cache validity. A unit test validates `palette.json` against
`palette.schema.json` with JSON Schema draft 2020-12.

`services/map/palette.py` is the only module permitted to know colour values. It
validates the file at load time and emits style tokens into GeoJSON features, so
no component and no style file spells a colour. A unit test enforces this by
failing on any six-digit hex literal anywhere under `services/map` outside
`palette.json`.

### Validation is part of the specification

The loader refuses a palette that breaks the promises above rather than
rendering it:

| Rejected | Why |
| --- | --- |
| duplicate `glyph` | colour would become the only channel for amount |
| duplicate dash signature | colour would become the only channel for road condition |
| marker size decreasing as severity rises | size is a redundant channel and must follow the ramp |
| gap or overlap in amount ranges, or ranges not reaching 100 % | an unclassified report would render with no style |
| lowercase hex | two spellings of one colour make palette diffs unreviewable |
| absurd contrast floors, `dash` on a solid line, two ranged stale buckets | malformed input reaching the renderer is a runtime 500 |

### Staleness

`staleness.ttl_hours` is 168 (7 days), matching the README. A report older than
the TTL resolves to the `unknown` bucket, which renders 50 % grey with a hollow
circle. The TTL is declared in the palette rather than in service config because
it is a *rendering* rule: Feature 23 computes staleness, Feature 29 draws it,
and both must agree on one number.

### Cache coupling

`Palette.etag` returns `W/"dwms-palette-<content hash>"`: a formatting-independent
sha256 of the parsed palette, truncated to 16 hex digits. The viewport endpoint
(Feature 24) caches responses; any change to the palette invalidates that cache by
construction, so the two features stay consistent without a shared config file and
without depending on whoever edited the palette to bump a number. Reformatting the
JSON — indentation, key order — leaves the ETag unchanged, which is the behaviour a
cache wants.

## Measured accessibility evidence

Produced by `python services/map/style/palette_contrast.py` against the
reference basemap `#F2F0EB`. WCAG 2.2 SC 1.4.11 floor 3:1, SC 1.4.3 floor 4.5:1.

| Dimension | Pairing | Ratio | Verdict |
| --- | --- | --- | --- |
| amount/empty | fill vs outline | 5.13:1 | pass |
| amount/low | fill vs outline | 8.83:1 | pass |
| amount/moderate | fill vs outline | 5.65:1 | pass |
| amount/high | fill vs outline | 5.62:1 | pass |
| amount/overflow | fill vs outline | 9.39:1 | pass |
| amount/unknown | fill vs outline | 10.30:1 | pass |
| road/good | stroke vs basemap | 6.91:1 | pass |
| road/degraded | stroke vs basemap | 3.34:1 | pass |
| road/unpaved | stroke vs basemap | 6.68:1 | pass |
| road/impassable | stroke vs basemap | 5.77:1 | pass |
| legend text | text vs background | 17.40:1 | pass |

Markers are compared against their own outline rather than against the basemap
because the outline *is* the shape boundary: `low` (amber) sits at 1.73:1 against
the basemap and `unknown` at 1.48:1, which is why each bucket declares the
outline that gives it the highest available contrast. A single neutral outline
does not work — white fails against amber (1.97:1) and near-black fails against
deep purple (1.86:1).

Distinctness under simulated protanopia, deuteranopia and tritanopia was
measured for all 15 amount pairs; every pair exceeds CIE76 ΔE 10 on hue alone
(minimum: `low`/`moderate` at 13.0 under deuteranopia). Glyph and size
redundancy is therefore not load-bearing for colour blindness — it is
load-bearing for **greyscale print**, where `empty` (luminance 0.155) and `high`
(0.137) are nearly identical.

## Consequences

**Positive**

- The specification is executable: a palette that quietly breaks accessibility
  cannot merge, because the loader rejects it and CI runs the contrast report.
- Features 26, 29, 40 and 44 consume one stable contract instead of four
  interpretations of a Markdown table.
- Palette changes are reviewable as data diffs with a version bump and an ADR.

**Negative / accepted costs**

- Two encodings per dimension make the legend larger. This is the price of
  legibility without hovering.
- Marker glyphs require a sprite atlas or an inline SVG mapper per glyph id;
  MapLibre cannot draw arbitrary vector glyphs from data properties alone. The
  frontends must map `marker_glyph` to a symbol layer / sprite, which is
  Feature 40's work.
- `cross-hatch` is not a native MapLibre line pattern: the renderer must
  implement it as two offset dashed line layers at ±2 px with `hatch_gap`
  spacing. This is stated here so Feature 26 does not rediscover it.

## Resolved weakness — degraded road colour (v1.0.1)

The initial v1.0.0 shipped `#F57F17` ("Degraded") at **2.33:1** against the
reference basemap, which failed SC 1.4.11 on colour alone. The dash pattern
was argued as a redundant channel, but redundancy complements contrast rather
than replacing it. Following review feedback (GitHub Copilot, PR #124), the
degraded road stroke is migrated to `#C86A00`, which preserves the hue, keeps
the dash pattern, and measures **3.34:1** — above the 3:1 graphic floor.

The README originally specified `#F57F17` for degraded roads. This PR updates
that value to `#C86A00` (v1.0.1) to meet the 3:1 graphic contrast floor. The
initial v1.0.0 shipped `#F57F17` at 2.33:1 against the reference basemap, which
failed SC 1.4.11. v1.0.1 restores a compliant value while preserving the hue
and the dash pattern.

The contrast gate in `services/map/style/palette_contrast.py` now requires
every road stroke to meet the configured graphic contrast floor; dash patterns
are retained as a separate redundant-encoding check (see
`test_road_conditions_are_distinguishable_without_colour`).

## Bucket id aligned with the data — `clear` → `empty` (v2.0.0)

The waste-report API (`docs/api/locations.yaml`, Feature 18), the reporter app
contract and its tests all exchange `amount_bucket` values of `empty | low |
moderate | high | overflow`. The palette named the lowest bucket `clear`, so a
report at 0–10 % would have missed the lookup in Feature 26/40 and rendered as
an unknown amount. The id is now `empty`; the display label stays **Clear**,
matching the README's "Empty / clear".

This is a MAJOR bump because consumers key on the id, not on the label.

Note on `unknown`: unlike the other six buckets it is **not** a value the report
API returns. The map derives it from report age (`now - reported_at >
staleness.ttl_hours`, Feature 23) and renders 50 % grey with a hollow glyph.

## Alternatives considered

| Alternative | Rejected because |
| --- | --- |
| One continuous colour ramp for urgency | Forces a false ordering between amount and road condition; two facts, one channel. |
| Choropleth / hex-bin aggregation | Overstates precision — reported amounts are buckets, not measurements. |
| Colour-blind-safe 6-colour palette replacing the README's hexes | Deviates from a documented specification without instructor sign-off; the redundancy channels already carry the information. |
| HSV colour rotation with no redundant channels | Fails greyscale print and the accessibility requirement outright. |
| TTL in service environment variables | Two services would hold two thresholds and disagree at the boundary. |
| Per-request palette reload | The loader caches on file mtime; request-path JSON parsing is wasted work on the viewport endpoint. |

## References

- WCAG 2.2 SC 1.4.3 (contrast, text) and SC 1.4.11 (contrast, non-text)
- Viénot, Brettel & Mollon (1999), *Digital video colourmaps for checking the
  legibility of displays by dichromats* — basis for the simulation matrices
- `README.md` → Map & Color Palette Specification
- `services/map/style/palette.json` (v2.0.0), `services/map/palette.py`,
  `services/map/tests/test_palette.py`
