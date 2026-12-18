# Report API layer (Feature 43)

**Service:** `frontend/reporter` · **Owner (IMP):** Nathanael, GitHub `Nathanaelkam` · **Status:** draft

!!! note
    The code described here is in pull request #204 (Feature 43, Objective 1). Until that pull request is merged, treat this page as a description of work under review.

## Purpose

The Reporter app must send waste reports to the report API (Feature 18), which is not merged yet. This feature provides the shared types and a mock API that follows the same contract, so the report form, the offline queue and the tests can be built now. The app talks to a `ReportApi` interface, so the mock can later be replaced by the real HTTP client by changing one line.

For a plain-language version, read the [guide](../guides/report-api-layer.md).

## Where it fits

```mermaid
flowchart LR
  Form["Report form (planned)"] --> Api["ReportApi interface"]
  Api --> Mock["Mock API (this feature)"]
  Api -.-> Http["HTTP client (planned)"]
  Http --> Gateway --> Locations["locations service (Feature 18)"]
```

The offline queue (planned) sits between the form and the API and reacts to the network-failure signal (`ApiError` with status `0`).

## API

The contract is not copied here. It is defined in `docs/api/locations.yaml` (Feature 18) and `docs/api/reporter-pwa.yaml` (Feature 44), and the types in `src/types/report.ts` are copied from those two files. The calls of the `ReportApi` interface are:

| Method | Real endpoint | Notes |
|---|---|---|
| `createReport(body, idempotencyKey)` | `POST /v1/api/locations/reports` | The key is sent as the `X-Idempotency-Key` header, never in the body |
| `listReports(query)` | `GET /reports` | Filters `amount_bucket`, `waste_type`, `status`, `limit` |
| `getReport(id)` | `GET /reports/{id}` | |
| `updateReport(id, patch, expectedVersion)` | `PATCH /reports/{id}` | The version is sent as `If-Match` |

### Report body (`ReportCreate`)

| Field | Required | Rule |
|---|---|---|
| `latitude` | yes | Number from -90 to 90 |
| `longitude` | yes | Number from -180 to 180 |
| `accuracy_m` | no | Number from 0 to 10000 |
| `location_source` | no | `gps` or `manual_pin` (`sensor` is for IoT devices only) |
| `amount_bucket` | yes | `empty`, `low`, `moderate`, `high`, `overflow` |
| `waste_type` | yes | `household`, `plastic`, `organic`, `construction`, `electronic`, `hazardous`, `mixed`, `other` |
| `description` | no | At most 500 characters |
| `observed_at` | no | ISO 8601 date-time, not in the future; defaults to the receive time |

Unknown fields are rejected.

### Behaviours the specification cannot show

- **Idempotency:** the same idempotency key returns the first report and creates no second one. A request that is rejected does not use up its key.
- **Versions:** an update must carry the report's current `version`. An outdated version fails with 412 and an empty update fails with 422.

## Data model

N/A: the mock keeps reports in memory only. The offline queue (a `QueuedReport` record stored in IndexedDB, database `dwms-reporter`, store `outbox`) is planned and specified in `docs/api/reporter-pwa.yaml`.

## Configuration

N/A for now. The switch between the mock and the HTTP client (`VITE_API_MODE`) is planned. In development the mock is available in the browser console as `__mockReportApi`; `__mockReportApi.simulateNetworkFailure = true` makes every call fail with status `0`.

## Errors

| Code | Status | When |
|---|---|---|
| Network failure | `0` | No answer (simulated by the mock; mapped from a failed request in the HTTP client) |
| Not found | `404` | The report id does not exist |
| Version mismatch | `412` | The report changed since it was read |
| Validation failed | `422` | Unknown field, wrong enum value, value out of range, description too long, future `observed_at`, or an empty update. The error lists the faulty fields |

## Design choices

| Choice | Why |
|---|---|
| The app uses a `ReportApi` interface | One switch point; the form never changes when the real client arrives |
| The idempotency key is a separate parameter | The API rejects unknown body fields and takes the key as a header |
| Types copied from the YAML contracts | One source of truth |
| API types in snake_case | Same names as on the wire, no conversion layer |
| The mock returns copies | A real server never returns its own memory; an early bug came from returning stored objects |
| The mock validates like the real API | The form is tested against the real rules before the real API exists |
| No colors in this code | The palette lives in `services/map/style/palette.json` |

## Run and test locally

```bash
cd frontend/reporter
pnpm install
pnpm typecheck
pnpm test
pnpm test:coverage
```

`pnpm test:coverage` prints a coverage table and writes `coverage/index.html`.

## Test report

| Test file | Tests | Result |
|---|---|---|
| `mockReportApi.test.ts` | 13 | all pass |
| `mockReportApi.boundary.test.ts` | 29 | all pass |
| Total | 42 | 42 passed, 0 failed |

**Why these tests.** Behaviour tests check each rule of the contract in the normal case. Boundary tests check each limit just inside (must be accepted) and just outside (must be refused), because data errors happen at the edges. They protect Objective 1: valid data only, no duplicate reports, and no silent loss or overwrite.

**Coverage.** 100 % of statements, branches, functions and lines (the test files and `src/api/index.ts` are excluded). Before the boundary tests it was 95.6 % of statements and 86.3 % of branches.

| Field | Accepted | Rejected with 422 |
|---|---|---|
| `latitude` | -90, 90 | -90.0001, 90.0001, text, NaN |
| `longitude` | -180, 180 | -180.0001, 180.0001 |
| `accuracy_m` | 0, 10000 | -1, 10001 |
| `description` | empty, 500 characters | 501 characters, `null` |
| `location_source` | `gps`, `manual_pin` | `sensor`, any other word |
| `observed_at` | a past date | a future date, "yesterday", a number |

**Review of the results.** No defect was found at the limits. Full coverage shows that every line ran, not that every assertion is strong. The mock is only as accurate as our reading of the YAML files and has not been run against the real API.

## Limits and known gaps

- The form, GPS capture, offline queue and HTTP client are not built yet.
- Not settled by the contract (to confirm with the Feature 18 owners): the same key with a different body currently returns the first report; an empty `description` is accepted; `description: null` is rejected.
- The header is named `Idempotency-Key` in `locations.yaml` and `X-Idempotency-Key` in `reporter-pwa.yaml`; the client follows the second.
- Photos are a separate feature and are not part of the report request.

## Recommendations

- **Testers:** use the contract values (lowercase values, `manual_pin`), check that a retry leaves exactly one report, and reuse the boundary table.
- **Documentation writers:** take field names and values from the YAML files, and mark what is built and what is planned.
- **Other implementers:** the HTTP client must send the key as a header, map a failed request to status `0`, and send `If-Match` on updates. The form must send snake_case fields and no photo in the body.

## Related

- Pull request #204 (code and tests)
- [Guide in plain language](../guides/report-api-layer.md)
- Contracts: `docs/api/locations.yaml` and `docs/api/reporter-pwa.yaml`
