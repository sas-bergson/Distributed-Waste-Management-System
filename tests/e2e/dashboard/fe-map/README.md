# Feature 40 E2E tests: map view and filters (`40/TEST`)

Failing-first end-to-end tests for **Feature 40** (`frontend/dashboard`). They describe
what `40/IMP` must build and fail until it exists.

## Contracts these tests follow

| Contract | Source | Used for |
|---|---|---|
| Viewport | `docs/api/map.openapi.yaml` (Feature 24, PR #153) | `GET /v1/viewport`, bounding box, GeoJSON features |
| Palette v2.0.0 | `services/map/style/palette.json` (Feature 25, PR #243) | colours, shapes, road patterns, 168 h staleness |

Assumptions where no contract exists are marked `PENDING` in `contract.ts`.

## What is tested

| File | Covers |
|---|---|
| `map-view.spec.ts` | Markers load; valid bounding box and no tenant sent; new request after panning; location details; empty area; `503` and retry |
| `map-palette.spec.ts` | Colour and shape per waste level; stale report shown as unknown; legend with text labels |
| `map-filters.spec.ts` | Waste-level filter, road-condition filter, clear filters |

All tests run against a mocked viewport endpoint. No real stack is needed.

## Run

```bash
cd tests/e2e/dashboard/fe-map
npm ci
npx playwright install chromium
npm run typecheck
npx playwright test --list
DASHBOARD_URL=http://localhost:3000 npm test
```

## Expected result today

Every test fails, because `frontend/dashboard` is not built yet.

## Known gaps

- The viewport contract has no filter parameters.
- The page route and the `data-testid` names are not yet agreed with 40/IMP.
- Road lines are drawn on the map canvas and no contract serves them, so only their
  legend entries are tested.
- Clustering (Feature 27) and freshness and request-state filters are not covered yet.
