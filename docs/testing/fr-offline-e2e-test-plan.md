# Test plan: Feature 43, Report form + offline

- **Branch:** `test/obj1/fr-offline-e2e` (role: TEST)
- **Implementation under test:** `feat/obj1/fr-form` (`frontend/reporter/`)
- **Depends on:** Feature 18, report API (`feat/obj1/report-api`)
- **Tests live in:** `tests/e2e/reporter/` (Playwright)

Selectors, endpoint and IndexedDB names are **assumptions** held in `tests/e2e/reporter/contract.ts`.
Agree them with the IMP, then update that one file.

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
| A3 | Waste type select | Agreed list only |
| A4 | Submit empty | Field errors shown, **0** requests |
| A5 | lat 91/-91, lon 181/-181, non-numeric, empty | Per-field error, 0 requests |
| A6 | Boundaries lat 90 / lon 180 | Accepted |
| A7 | "Use GPS" with permission | lat/lon auto-filled |
| A8 | GPS denied | Pin-drop / manual entry fallback (README requirement) |
| A9 | Valid submit | One POST, correct payload, success toast |
| A10 | After success | Form reset |
| A11 | Server 422 | Error shown, **not** queued |
| A12 | Double-click submit | One request |
| A13 | HTML in notes | Not executed (XSS) |

### B. Offline queue and sync: `report-offline.spec.ts`

| # | Case | Expected |
|---|------|----------|
| B1 | Go offline / online | Offline banner appears / disappears |
| B2 | Submit offline | No network call; queue count 1; record in IndexedDB; status `pending` |
| B3 | Reload while offline | Queue still shows 1 |
| B4 | Close and reopen tab | Record still in IndexedDB |
| B5 | Reconnect | Auto-sync, queue 0, IndexedDB empty |
| B6 | 3 reports offline | Synced in FIFO order |
| B7 | Long offline gap | `captured_at` = capture time, not sync time |
| B8 | Server 5xx on sync | Stays queued, retried, eventually synced |
| B9 | Server 422 on sync | Marked `failed`, **no** infinite retry |
| B10 | 401 on sync | Report kept, not discarded |
| B11 | Connection drops mid-sync | Unsent items remain queued |
| B12 | Retry after failure | Same `Idempotency-Key` (= `client_id`) reused |
| B13 | Online/offline flapping | Report sent once |
| B14 | Two tabs | Report sent once |

### C. Blocked on other features (`test.fixme`)

- Photo offline sync (Feature 19)
- Cold-start with no network (service worker, Feature 44)

### D. Manual checks (not automatable, put in the PR)

1. Chrome DevTools -> Network -> *Offline*, submit, go *Online*; screenshot the queue emptying.
2. Real phone in airplane mode (or throttled "Slow 3G") using GPS.
3. Run `docker compose up`, sync a report, confirm the row with
   `SELECT id, ST_AsText(geom), amount_bucket FROM reports ORDER BY created_at DESC LIMIT 1;`
   (adjust the table name to the real schema).

## 3. Run locally

```bash
cd tests/e2e
pnpm install                    # or npm install
npx playwright install chromium
REPORTER_URL=http://localhost:5173 pnpm test:reporter
```

Until `feat/obj1/fr-form` exists, **every test is expected to fail**. That is the required "first artefact".
