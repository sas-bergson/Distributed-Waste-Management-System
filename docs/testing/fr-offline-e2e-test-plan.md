# Test plan: Feature 43, Report form + offline

- **Branch:** `test/obj1/fr-offline-e2e` (role: TEST)
- **Implementation under test:** `feat/obj1/fr-form` (`frontend/reporter/`)
- **Depends on:** Feature 18, report API (`feat/obj1/report-api`)
- **Tests live in:** `tests/e2e/reporter/` (Playwright)

The API contract (endpoint, field names, enums, idempotency header, queue record) follows
`docs/api/locations.yaml` (Feature 18) and `docs/api/reporter-pwa.yaml` (Feature 44).
Only the `data-testid` selectors and the IndexedDB database/store names are assumptions, held in
`tests/e2e/reporter/contract.ts`. Agree them with the implementer, then update that one file.
`tests/e2e/reporter/fr-a11y/` belongs to Feature 44 and is excluded from this config.

## 1. Test levels

| Level | Tool | What | Needs backend? |
|-------|------|------|----------------|
| E2E, mocked API | Playwright + `page.route` | Form, offline queue, sync logic | No, only the reporter app |
| E2E, real stack | Playwright against `docker compose up` | Report really lands in PostGIS | Yes (after Feature 18 merges) |
| Contract | Schemathesis or a JSON-schema check against `docs/api/` | Payload matches the OpenAPI spec | Spec only |

## 2. Test cases

### A. Form (online): `report-form.spec.ts`

| # | Case | Expected |
|---|------|----------|
| A1 | Page load | All fields and submit button visible |
| A2 | Amount select | Exactly: empty, low, moderate, high, overflow (README palette buckets) |
| A3 | Waste type select | Exactly the 8 API values: household, plastic, organic, construction, electronic, hazardous, mixed, other |
| A4 | Submit empty | Field errors shown, **0** requests |
| A5 | lat 91/-91, lon 181/-181, non-numeric, empty | Per-field error, 0 requests |
| A6 | Boundaries lat 90 / lon 180 | Accepted |
| A7 | "Use GPS" with permission | lat/lon auto-filled |
| A8 | GPS denied | Pin-drop / manual entry fallback (README requirement) |
| A8b | GPS report | `location_source: "gps"` and numeric `accuracy_m` |
| A8c | Manual location | `location_source: "manual_pin"` |
| A8d | Description 500 / 501 chars | 500 accepted, 501 rejected |
| A8e | Payload keys | Only keys allowed by `ReportCreate` (API rejects unknown fields) |
| A9 | Valid submit | One POST, correct payload, success toast |
| A10 | After success | Form reset |
| A11 | Server 422 | Error shown, **not** queued |
| A12 | Double-click submit | One request |
| A13 | HTML in notes | Not executed (XSS) |

### B. Offline queue and sync: `report-offline.spec.ts`

| # | Case | Expected |
|---|------|----------|
| B1 | Go offline / online | Offline banner appears / disappears |
| B2 | Submit offline | No network call; queue count 1; `QueuedReport` in IndexedDB (`local_id` ULID, `payload`, `queued_at`, `state: pending`, `attempts: 0`) |
| B3 | Reload while offline | Queue still shows 1 |
| B4 | Close and reopen tab | Record still in IndexedDB |
| B5 | Reconnect | Auto-sync, queue 0, IndexedDB empty |
| B6 | 3 reports offline | Synced in FIFO order |
| B7 | Long offline gap | `observed_at` = time of the report, not sync time |
| B8 | Server 5xx on sync | Stays queued, retried, eventually synced |
| B9 | Server 422 on sync | Marked `failed`, **no** infinite retry |
| B10 | 401 on sync | Report kept, not discarded |
| B11 | Connection drops mid-sync | Unsent items remain queued |
| B12 | Retry after failure | Same `Idempotency-Key` (= `local_id`) reused |
| B13 | Online/offline flapping | Report sent once |
| B14 | Two tabs | Report sent once |

### C. Blocked on other features (`test.fixme`)

- Photo offline sync (Feature 19)
- Server-side idempotent replay, no duplicate row (Feature 20)
- Cold start with no network is owned by Feature 44 (PR #102), not tested here

### D. Manual checks (not automatable, put in the PR)

1. Chrome DevTools -> Network -> *Offline*, submit, go *Online*; screenshot the queue emptying.
2. Real phone in airplane mode (or throttled "Slow 3G") using GPS.
3. Run `docker compose up`, sync a report, confirm the row with
   `SELECT id, ST_AsText(location), amount_bucket, waste_type, created_at FROM locations.waste_reports ORDER BY created_at DESC LIMIT 1;`

## 3. Run locally

```bash
cd tests/e2e
pnpm install                    # or npm install
npx playwright install chromium
REPORTER_URL=http://localhost:5173 pnpm test:reporter
```

Until `feat/obj1/fr-form` exists, **every test is expected to fail**. That is the required "first artefact".

## See also

- [Design decisions](fr-offline-e2e-design.md)
- [Diagrams](fr-offline-e2e-diagrams.md)
- [Results, bandwidth and coverage](fr-offline-e2e-results-and-coverage.md)
- [Recommendations](fr-offline-e2e-recommendations.md)
