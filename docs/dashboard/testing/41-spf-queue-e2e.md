# Feature 41: SPF queue and live status tests

**Author:** Egbe Michel Tambe (Feature 41, TEST) · **Suite:** `tests/e2e/dashboard/fe-spf/` · **Status:** failing-first · **Last updated:** 2026-12-13

These end-to-end tests describe what the SPF queue in the operations dashboard must do:

- load and sort the queue
- request the SPF
- follow each request live without a refresh
- never show another district's data

They are written **before** the dashboard exists, so they currently fail. That is
deliberate: they are the target for Feature 41's implementation.

!!! info "Status: failing-first"
    The suite fails today because `frontend/dashboard` is not built yet. A failure only
    means something once the dashboard runs on `DASHBOARD_URL`.

## What is tested

### Queue (`spf-queue.spec.ts`)

| Behaviour | Expected |
|---|---|
| Queue loads on mount | All requests of the operator's tenant are listed |
| Default order | `REQUESTED` first (most overflowing, then oldest), then `IN_PROGRESS`, then `COLLECTED` |
| Request the SPF | `POST /v1/api/requests` with `{ "location_id": … }` and **no tenant in the body** |
| Duplicate dispatch | The button is disabled while a request for that location is active; only one `POST` is sent |
| State tabs and search | `IN_PROGRESS` shows one row; searching "Bastos" shows one row |
| Row selection | Clicking a row opens the location detail drawer |

### Live status (`spf-live-status.spec.ts`)

| Behaviour | Expected |
|---|---|
| Connection | A new single-use ticket, then `/api/v1/realtime/ws?ticket=…`, and nothing else in the URL |
| Subscription | `subscribe` to `spf_requests` and `waste_reports`, **without any tenant identifier** |
| Live transitions | `IN_PROGRESS` with ETA, then `COLLECTED`, update the badge, ETA and `aria-live` region without a refresh |
| Bucket reset | A `waste_report.updated` event turns the map marker's bucket to `empty` |
| Duplicates and late events | The same `event_id`, or a lower `version`, changes nothing |
| Dropped connection | A new ticket, then `subscribe` with `resume_from` set to the last `stream_id` |
| Replay too old | On `resync_required`: reload the queue over REST, then subscribe again without `resume_from` |
| Keyboard | Tabs and rows work with **Enter** |

### Tenant isolation (`spf-tenant-isolation.spec.ts`)

| Behaviour | Expected |
|---|---|
| Event from another tenant | A tenant B request is **never delivered** to a tenant A browser socket |
| Control | Tenant A's own event **is** delivered, so silence is meaningful |
| Foreign subscription (T9) | Subscribing to `spf_requests/<B's request id>` gets `error` with code `unknown_topic`, which does not reveal that the request exists |

## How the live flow is checked

```mermaid
sequenceDiagram
    autonumber
    participant D as Dashboard (browser)
    participant G as Gateway
    participant R as Realtime
    D->>G: GET /v1/api/requests
    G-->>D: queue of tenant A
    D->>G: POST /api/v1/realtime/tickets
    G-->>D: single-use ticket
    D->>R: WebSocket /api/v1/realtime/ws?ticket=…
    R-->>D: hello
    D->>R: subscribe [spf_requests, waste_reports]
    R-->>D: subscribed
    R-->>D: event request.state_changed (IN_PROGRESS, v2)
    Note over D: badge, ETA and aria-live update
    R--xD: close 1001 (deployment)
    D->>G: POST /api/v1/realtime/tickets (new ticket)
    D->>R: subscribe … resume_from = last stream_id
```

## Why two kinds of tests

!!! warning "Isolation is a server guarantee"
    Hiding another district's events in the browser is **not** isolation: the data would
    already have left the server. So the isolation suite runs against a **real stack** and
    records every frame the browser receives. The mocked suites only check what the dashboard
    controls itself: it never sends a tenant identifier, and it follows the protocol.

| Suite | Runs against | Why |
|---|---|---|
| Queue, live status | Mocked Requests API and realtime server (`mocks.ts`) | Can run before any backend exists; the mocks behave like the published contracts |
| Tenant isolation | Real gateway + requests + realtime | Only a real server can prove that data never leaves for the wrong tenant |

## How to run it

**Before you start:** Node.js 20+, and the dashboard running locally for the mocked suites.

```bash
cd tests/e2e/dashboard/fe-spf
npm ci
npx playwright install chromium
npm run typecheck                            # no TypeScript errors
npx playwright test --list                   # 12 tests in 3 files
DASHBOARD_URL=http://localhost:3000 npm test
```

The isolation suite is skipped unless these variables point to a **freshly seeded** stack.
A location can hold only one active request, so a second run on the same data gets
`409 ACTIVE_REQUEST_EXISTS`.

| Variable | Meaning |
|---|---|
| `DWMS_GATEWAY_URL` | Gateway base URL, e.g. `http://localhost:8080` |
| `DWMS_TENANT_A_TOKEN`, `DWMS_TENANT_B_TOKEN` | Access tokens of a `supervisor` in tenants A and B |
| `DWMS_TENANT_A_LOCATION_ID`, `DWMS_TENANT_B_LOCATION_ID` | A waste location in each tenant with no active request |

```bash
npm run test:isolation
```

## Expected result today

| Suite | Result | Reason |
|---|---|---|
| Type check | Passes | |
| Queue, live status | **Fail**: `ERR_CONNECTION_REFUSED` | No dashboard on `DASHBOARD_URL` yet |
| Tenant isolation | **Skipped** | No stack configured |

**Troubleshoot:**

- A test times out on `expect.poll(() => rt.subscriptions().length)`: the dashboard never sent
  `subscribe`. Check that it requests a ticket first.
- `toHaveCount` fails on rows: check the `data-testid` values in `contract.ts`.

## Contracts and known gaps

The tests follow these contracts. Where none exists yet, the assumption is marked `PENDING`
in `contract.ts`.

| Contract | Source |
|---|---|
| Requests API (`/v1/api/requests`, `SpfRequest`) | [PR #178](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/178) |
| Realtime protocol (tickets, events, resume) | [ADR-0003, PR #287](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/287) |
| Tenant guard (rule G6, case T9) | [PR #264](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264) |
| Queue behaviour | [Feature 41 guide, PR #125](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/125) |

Open questions, discussed on [PR #231](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/231). Settled there: the event field is `state`, as in #178, and bucket ids are lowercase, as in #243 and #153.

1. PR #178 has no list endpoint. 41/IMP proposes `GET /v1/api/requests` (Discussion #300, PR #304).
2. The prefixes differ: `/v1/api/...` (#178) vs `/api/v1/realtime/...` (#287). This needs one answer from the gateway owner; the tests keep each path in one constant in `contract.ts`.
3. No contract has a short place name: the queue shows and searches the Locations report `description` (#95).
4. The suite has its own Playwright setup until Feature 50 provides a shared harness.
