# Stale grey rendering (Feature 29)

**Service:** `map` · **Owner (IMP/DOC):** Glory Maya May (@Glorymaya) · **DOC:** Asiru Abdullahi Yakubu (ICTU20261113, @eddin2005) · **Status:** draft — palette half exists, renderer planned; owner tutorial on `docs/obj2/stale-guide` · **Owner review:** pending — the owner has not confirmed this page

## Purpose

A report older than the time-to-live (TTL) must not look fresh. Feature 29 renders stale reports in the palette's `unknown` bucket — grey, 50% opacity, hollow glyph — so no operator trusts an old "overflow" colour. Every fresh-looking marker is a promise the data is current; this feature keeps that promise honest.

## Where it fits

```mermaid
flowchart LR
  Report[reports<br/>Feature 18/23] --> Stale[staleness check<br/>Feature 29]
  Stale -->|"fresh"| Bucket[amount bucket]
  Stale -->|"older than TTL"| Unknown[unknown bucket<br/>palette fallback]
  Bucket --> Style[style tokens<br/>Feature 25]
  Unknown --> Style
```

Feature 29 depends on Feature 23 (staleness TTL, `SUB_MODULES.md`, Week 6). Feature 23 computes staleness on the location record; the palette falls back to `unknown` when `now - reported_at` exceeds `staleness.ttl_hours` (168 hours = 7 days).

## API

No new HTTP API. The behaviour shows up inside the viewport (Feature 24) and tile (Feature 28) responses: a stale location arrives with bucket `unknown`, and the client renders the palette's grey tokens.

| Call | Returns | Notes |
|---|---|---|
| `Palette.amount_bucket(percent, reported_at=..., now=...)` | bucket mapping | Returns `unknown` when the report is older than the TTL |
| `Palette.ttl` | `timedelta` | `staleness.ttl_hours` as a duration — the one TTL both services must share |

## Data model

No new tables. Inputs are the report timestamp (`reported_at`) and the palette TTL. `unknown` is **not** a value the report API returns; the map derives it from age (ADR 0001).

## Configuration

The feature needs no environment variables. The TTL lives in the palette, not in service settings, because two services must agree on it:

| Setting | Value | Where |
|---|---|---|
| TTL | 168 hours (`ttl_hours`) | `staleness` in `services/map/style/palette.json` |
| Fallback bucket | `unknown` | `staleness.fallback_bucket` |

## Errors

| When | Behaviour |
|---|---|
| Percentage outside 0–100, NaN, or infinite | `PaletteError` — the value cannot be classified |
| No percentage, or report older than TTL | `unknown` bucket (not an error) |
| Fallback bucket missing from the palette | Load-time `PaletteError` |

## Run and test locally

```bash
python -m pip install -r services/map/requirements-dev.txt
python -m pytest services/map/tests -q
```

The palette suite checks the TTL boundary at 168 hours. Planned: the TEST deliverable `test/obj2/stale-e2e` — an old report renders grey, a fresh one keeps its bucket, in both the viewport and the dashboard.

## Limits and known gaps

- Feature 23 computes staleness on the location record; this module recomputes it only when a caller passes `reported_at`. The two must use the same TTL (palette page, Limits).
- The renderer half (map and tiles actually drawing grey for `unknown`) is planned work — Feature 40 and Feature 28 must honour it.
- Owner confirmed: Glory Maya May (@Glorymaya). Her tutorial is `docs/tutorials/stale-grey-rendering.md` on branch `docs/obj2/stale-guide` (commit `f9aaace`). The tutorial gives simple examples, the 7-day rule, the grey style, and the accessibility note. It links here, it is not copied.
- DOC deliverable for this feature: `docs/obj2/stale-guide`.
- Owner tutorial: `docs/tutorials/stale-grey-rendering.md` (@Glorymaya, `f9aaace`)

## Related

- Palette page: `docs/map/reference/palette.md`, "Palette loader and style tokens" (Feature 25), for the bucket table, the TTL and the error list. The page arrives with PR #243, so it is not a link here yet.
- ADR 0001 — Palette v2.0.0: `docs/architecture/adr/0001-palette-v1.md`
- Catalogue entry: `SUB_MODULES.md`, Group 5, Feature 29 (`feat/obj2/stale-render`, PS map, depends on 23)
