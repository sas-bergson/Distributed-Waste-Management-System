# Palette loader and style tokens (Feature 25)

**Service:** `map` · **Owner (IMP):** Asiru Abdullahi Yakubu (@eddin2005) · **Status:** stable

## Purpose

Feature 25 turns the palette specification into one versioned data file and one
loader. `services/map/style/palette.json` is the only file in the repository that
holds colour values. `services/map/palette.py` reads that file, refuses a palette
that breaks the accessibility rules, and returns the style tokens and the legend
payload that the map and the frontends draw with. The map service, the dashboard
and the reporter app use this module; no client writes a colour itself.

## Where it fits

```mermaid
flowchart LR
  P[palette.json] --> L[palette loader]
  L --> T[style tokens]
  L --> G[legend payload]
  R[waste report<br/>Feature 23] --> B[amount bucket<br/>resolution]
  B --> T
  T --> M[GeoJSON feature<br/>Feature 24 / 26]
  G --> U[dashboard legend<br/>Feature 40]
  M --> C[map renderer]
```

The loader is a library, not a network service. It reads one file from disk and
answers in memory. The viewport endpoint (Feature 24) and the frontends (Features
26, 29, 40, 44) are its consumers; it calls no other service.

## API

The feature has no HTTP API, so there is no OpenAPI file in `docs/api/` and no
`swagger-ui` block on this page. The public interface is the Python module.

| Call | Returns | Notes |
|---|---|---|
| `load_palette(path=None)` | `Palette` | Reads and validates the file; raises `PaletteError`. Default path is `services/map/style/palette.json`. |
| `get_palette(path=None)` | `Palette` | Cached copy, re-read only when the file's modification time changes. Use this on a request path. A missing file raises `PaletteError`, like `load_palette`. |
| `Palette.amount_bucket(percent=None, *, flagged=False, reported_at=None, now=None)` | bucket mapping | Resolves a report to one of the six amount buckets. See the table below. |
| `Palette.bucket(bucket_id)` | bucket mapping | Raises `PaletteError` for an unknown id. |
| `Palette.road(condition_id)` | road mapping | Raises `PaletteError` for an unknown id. |
| `Palette.style_properties(amount, road=None)` | `dict` | Style tokens for one GeoJSON feature: fill, opacity, outline, outline width, size, glyph, and optionally stroke, width, pattern, dash, casing, and `road_hatch_width` / `road_hatch_gap` for the cross-hatch pattern. |
| `Palette.legend()` | `dict` | Both dimensions, sorted by `order`, plus two notes. One call gives the whole legend. |
| `Palette.etag` | `str` | Weak validator `W/"dwms-palette-<16 characters>"`, derived from the file content, not from `version`. |
| `Palette.ttl` | `timedelta` | `staleness.ttl_hours` as a duration. |
| `Palette.composite_on_basemap(bucket)` | `str` | The fill as it appears over the reference basemap, after opacity. |
| `contrast_ratio(foreground, background)` | `float` | WCAG 2.2 contrast ratio. |
| `relative_luminance(colour)` | `float` | WCAG 2.2 relative luminance. |
| `flatten(colour, opacity, background)` | `str` | Source-over composite of a translucent fill. |

### Amount bucket resolution

| Input | Bucket id | Label |
|---|---|---|
| 0 – 10 % | `empty` | Clear |
| more than 10 %, up to 40 % | `low` | Low |
| more than 40 %, up to 70 % | `moderate` | Moderate |
| more than 70 %, up to 90 % | `high` | High |
| more than 90 %, up to 100 % | `overflow` | Overflow |
| `flagged=True` | `overflow` | Operator escalation wins over the percentage |
| no percentage, or a report older than the TTL | `unknown` | Unknown / stale |

The `unknown` id is not a value the report API returns. The loader derives it from
report age, so a stale report never keeps a confident colour.

### Road conditions

| Id | Pattern | Dash |
|---|---|---|
| `good` | solid | none |
| `degraded` | dashed | `[6, 4]` |
| `unpaved` | dotted | `[1, 3]` |
| `impassable` | cross-hatch | none; uses `hatch_width` 1 and `hatch_gap` 3 |

## Data model

The feature owns one JSON document and one JSON Schema. It has no database and no
events.

`services/map/style/palette.json`, version 2.0.0:

| Key | Meaning |
|---|---|
| `version` | Semver of the palette. Consumers report it in style tokens and in the legend. |
| `defaults` | Reference basemap, marker outline width (1.5), legend text and background colours, graphic contrast floor (3.0), text contrast floor (4.5). |
| `staleness` | `ttl_hours` 168, the rule in words, and `fallback_bucket` `unknown`. |
| `amount_buckets` | Six buckets, each with `id`, `label`, `range_label`, `fill`, `opacity`, `outline`, `size`, `size_rank`, `glyph`, `order`, `min_exclusive`, `max_inclusive`. |
| `road_conditions` | Four conditions, each with `id`, `label`, `range_label`, `stroke`, `width`, `pattern`, `dash`, `order`, and `hatch_width` / `hatch_gap` for the cross-hatch pattern. |
| `road_casing` | Stroke colour, opacity 0.9 and `extra_width` 3 for the line casing. |

`services/map/style/palette.schema.json` describes the same document as JSON
Schema draft 2020-12, and a test validates the file against it.

The two dimensions never share a channel. Amount is always the marker fill, plus
size and glyph. Road condition is always the line stroke, plus width and dash
pattern. Colour is never the only channel.

## Configuration

The feature needs no environment variables. The palette file is the
configuration.

| Setting | Value | Where |
|---|---|---|
| Palette path | `services/map/style/palette.json` | `DEFAULT_PALETTE_PATH` in `palette.py`; pass `path=` to override |
| Cache key | resolved path plus file modification time | `get_palette` |
| TTL | 168 hours | `staleness.ttl_hours` in the palette |
| Contrast floors | 3.0 graphic, 4.5 text | `defaults` in the palette |

The TTL and the contrast floors live in the palette, not in service settings,
because they are rendering rules that two services must share.

## Errors

All failures raise `PaletteError`, a `ValueError` subclass, at load time or at
lookup time. The loader never returns a half-valid palette.

| When | Example cause |
|---|---|
| The file is missing | Path does not exist; the message names the path |
| The file is not JSON | Parse error; the message gives the line |
| `version` is not semver | `1.0` or a number |
| A colour is not uppercase six-digit hex | Lowercase spelling, or a colour written as a name |
| Two amount buckets share an id or a glyph | A glyph is the redundant channel, so it must be unique |
| Amount ranges have a gap, an overlap, or stop below 100 % | A report would match no bucket |
| `size_rank` has a gap or the marker size falls as severity rises | Size must follow the ramp |
| Two road conditions share a dash signature | The condition would be distinguishable by colour only |
| `dash` is set on a solid line, or missing on a dashed one | Malformed style |
| More or fewer than one bucket has no range | Exactly one staleness fallback is allowed |
| `fallback_bucket` names no amount bucket | The staleness fallback must exist |
| A percentage is below 0, above 100, NaN or infinite | The value cannot be classified |
| An opacity is outside (0, 1] | Malformed style |
| `road_casing.opacity` is missing or outside (0, 1], or `extra_width` is negative | The casing would fail when style properties are rendered |
| A cross-hatch road condition lacks `hatch_width` or `hatch_gap`, or a condition with another pattern sets them | The hatch geometry must exist exactly where the pattern needs it |
| A bucket or condition id is unknown | Lookup failure |
| A colour cannot be parsed or an opacity is outside [0, 1] in `flatten` | Composite failure |

## Run and test locally

```bash
python -m pip install -r services/map/requirements-dev.txt
python -m pytest services/map/tests -q
python services/map/style/palette_contrast.py
```

The test suite checks the schema, the content-derived ETag (including that
reformatting the JSON does not change it), the bucket boundaries, the TTL
boundary at 168 hours, the legend payload, glyph uniqueness, the size ramp, the
contrast gates, road-pattern distinctness, the style tokens, the cross-hatch
tokens, the absence of colour literals in the service code, and twelve
deliberately broken palettes.

The contrast script prints the measured tables and exits with status 1 when a
pairing fails a floor. Paste its tables into a review when the palette changes.

## Limits and known gaps

- `services/map` has no HTTP layer in this increment. The loader is a library; the
  viewport endpoint (Feature 24) is its first network consumer.
- Marker glyphs need a sprite atlas or an inline SVG map per glyph id in the
  frontends. MapLibre cannot draw an arbitrary vector glyph from a data property,
  so Feature 40 must map `marker_glyph` to a symbol layer.
- `cross-hatch` is not a native MapLibre line pattern. The renderer must draw it as
  two offset dashed lines, spaced by `hatch_gap`.
- The palette gate runs in GitHub Actions (`.github/workflows/palette.yml`): the
  tests first, then the contrast script, and the job fails when either one fails.
  On a pull request into the shared repository the check runs only once the base
  branch contains that workflow file; until then it runs on the fork branch.
- Feature 23 computes staleness on the location record; this module recomputes it
  only when a caller passes `reported_at`. The two must use the same TTL.

## Related

- [ADR 0001 — Palette v2.0.0](../../architecture/adr/0001-palette-v1.md)
- Palette data: `services/map/style/palette.json`
- Schema: `services/map/style/palette.schema.json`
- Loader: `services/map/palette.py`
- Tests: `services/map/tests/test_palette.py`
- Contrast evidence: `services/map/style/palette_contrast.py`
- Pull request: #243
- Vector tiles that carry the bucket names instead of colours: ADR 0002,
  `docs/architecture/adr/0002-mvt-tiles.md` (pull request #240)
- DOC guide: `docs/map/guides/` is not written yet.
