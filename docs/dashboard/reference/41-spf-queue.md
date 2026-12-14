# SPF queue and live status (Feature 41)

**Service:** `frontend/dashboard` · **Owner (IMP):** Egbe Michel Tambe (@Egbemichel) · **Status:** draft (design agreed, code not started) · **Last updated:** 2026-12-13

!!! info "Status: draft"
    This page records the design the implementation will follow. The code is not written
    yet: Feature 36 (WebSocket hub) is not merged, so the queue is built first against the
    published contracts and the mocks of the Feature 41 test suite. Sections marked
    *pending* depend on contracts still under review.

## Purpose

The SPF queue sits next to the operator's map. It lists the collection requests of the
operator's district, lets the operator request the SPF for a waste location, and shows each
request move through `REQUESTED → ASSIGNED → IN_PROGRESS → COLLECTED` live, without a
refresh. It is what makes Objective 3 visible to operators.

## Where it fits

```mermaid
flowchart LR
    subgraph Browser["frontend/dashboard"]
        Q["SPF queue<br/>(Feature 41)"]
        M["Map view<br/>(Feature 40)"]
        S[("Queue store")]
        Q <--> S
        M <--> S
    end
    S -->|"GET /v1/api/requests"| GW["Gateway"]
    Q -->|"POST /v1/api/requests"| GW
    S -->|"GET /reports/{id}"| GW
    S -->|"POST /api/v1/realtime/tickets"| GW
    GW --> REQ["requests (F30)"]
    GW --> LOC["locations (F18)"]
    GW --> RT["realtime (F36)"]
    RT -. "events: spf_requests, waste_reports" .-> S
```

- **Reads:** the request list from `requests`, and each request's waste location from
  `locations` (joined in the browser; services never read each other's database).
- **Writes:** only `POST /v1/api/requests`, to request the SPF.
- **Live:** one WebSocket per tab, subscribed to `spf_requests` and `waste_reports`.
- **Shared with Feature 40:** the map and the queue read the same store, so selecting a
  row opens the location drawer on the map, and the reverse.

## API

### Endpoints used

| Call | Contract | Purpose |
|---|---|---|
| `GET /v1/api/requests` | **Proposed here**, see below | Load the queue (paged) |
| `POST /v1/api/requests` | Feature 30, PR #178 | Request the SPF for a location |
| `GET /reports/{report_id}` | Feature 18, PR #95 | Location of each row: `description`, `amount_bucket`, position |
| `POST /api/v1/realtime/tickets` | Feature 36, ADR-0003 (PR #287) | Single-use ticket before connecting |
| `GET /api/v1/realtime/ws?ticket=…` | Feature 36, ADR-0003 (PR #287) | WebSocket for live events |

### Proposed: list requests

The Requests contract has no list operation, and the queue cannot work without one. This
proposal copies every convention from contracts already in review (#178 for the request
shape, #95 for paging) and is for Feature 30 to accept into `requests.yaml`.

<swagger-ui src="../../api/requests-list.yaml"/>

### Realtime topics and events

| Topic | Events used | Effect in the queue |
|---|---|---|
| `spf_requests` | `request.created`, `request.state_changed` | Insert the row, or update its state, provider and ETA |
| `waste_reports` | `waste_report.updated` | Update the row's waste amount (for example `empty` after collection) |

The dashboard never sends a tenant identifier: the server derives the tenant from the ticket
(tenant guard G1/G6).

## Data model

All state lives in the browser. Nothing is stored on a server by this feature.

| Field in a queue row | Source |
|---|---|
| `id`, `location_id`, `state`, `priority`, `version`, `created_at`, `updated_at` | `SpfRequest` (#178) |
| `location_description`, `amount_bucket`, `coordinates` | Locations report (#95): `description`, `amount_bucket`, `longitude`/`latitude` |
| `assigned_provider`, `eta_minutes` | *Pending:* Feature 31 (assignment) has no contract yet |

**Rules the store applies to every event:**

1. Ignore an event whose `event_id` was already applied (replays can repeat events).
2. Ignore an event whose `version` is not higher than the row's current `version`.
3. Remember the last applied `stream_id`, and send it as `resume_from` when reconnecting.
4. On start, subscribe **before** loading the list and buffer events until the list has
   loaded, then apply the buffer with rules 1 and 2. Changes made between the read and the
   subscription are never lost (agreed with 30/IMP on PR #178).

**Display order:** `REQUESTED` first (most waste first, then longest wait), then `ASSIGNED`
and `IN_PROGRESS`, then the finished states. Waste amount order follows the palette:
`overflow`, `high`, `moderate`, `low`, `empty`, `unknown`.

```mermaid
stateDiagram-v2
    [*] --> Subscribing
    Subscribing --> Loading: subscribed, events buffered
    Loading --> Live: list loaded, buffer applied
    Live --> Reconnecting: socket closed (1001, 1013, 4408)
    Reconnecting --> Live: new ticket, subscribe with resume_from
    Reconnecting --> Loading: resync_required (reload with updated_since)
    Live --> SignedOut: close 4401 and renewal failed
    Live --> Blocked: close 4403
```

## Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `VITE_API_BASE_URL` | yes | `http://localhost:8080` | Gateway base URL for REST calls and tickets |
| `VITE_REALTIME_URL` | yes | `ws://localhost:8081` | WebSocket base URL. *Pending:* ADR-0003 proposes the gateway path `/api/v1/realtime/ws` instead |
| `VITE_DASHBOARD_PORT` | no | `3000` | Port of the Vite dev server |

All three already exist in `.env.example`. `VITE_*` values reach the browser, so they must
never hold secrets.

## Errors

How the queue reacts. Codes are those of #178 and ADR-0003.

| Situation | Code | What the operator sees |
|---|---|---|
| Location already has an active request | `409 ACTIVE_REQUEST_EXISTS` | The existing request is highlighted; no duplicate is created |
| Not allowed (for example a citizen) | `403 FORBIDDEN` | The dispatch button is hidden; a message explains why |
| Session expired | `401 UNAUTHORIZED`, close `4401` | Sign-in prompt; the queue is kept until signed in again |
| Requests or Locations unavailable | `503` | "Temporarily unavailable" banner with a retry |
| Replay too old | `resync_required` | Silent reload of the list, then live again |
| Channel forbidden | close `4403` | Live updates stop; a banner explains; no automatic retry |
| Server restarting | close `1001` | "Reconnecting…" indicator; retry with backoff (1 s, 2 s, 4 s … max 30 s) |

## Run and test locally

The implementation is not started, so there is nothing to run yet. The behaviour above is
already pinned by the Feature 41 test suite, which the implementation must pass:

```bash
cd tests/e2e/dashboard/fe-spf
npm ci && npx playwright install chromium
DASHBOARD_URL=http://localhost:3000 npm test
```

See the [Feature 41 testing page](../testing/41-spf-queue-e2e.md) for what each test checks.

## Limits and known gaps

| Gap | Owner | Status |
|---|---|---|
| List endpoint missing from the Requests contract | Feature 30 (@atobouh) | Agreed on PR #178: moves into `requests.yaml`, with `updated_at` ordering for `updated_since` and filter-bound cursors |
| Event names: `spf_request.*` vs `request.*` | Features 30 and 36 | Settled: `request.created` / `request.state_changed`, the names the producer publishes (ADR-0004; agreed by 36/DOC on #178) |
| `assigned_provider` and `eta_minutes` have no contract | Feature 31 | Unclaimed (Discussion #302) |
| Prefixes differ: `/v1/api/…` (#178, #174) vs `/api/v1/…` (#287, analytics) | Gateway owners | Open |
| Event payload field: `data.status` (#287 example) vs `state` (#178) | Feature 36 | Settled: `state`, as in #178 (#287 commit 825e84b) |
| No short place name in any contract; the queue shows the report `description` | Feature 18 | Open |
| One location request per row: a large district may need many `GET /reports/{id}` calls | Feature 41 | To measure; a batch read may be needed |

## Related

- Feature 41 tests: [testing page](../testing/41-spf-queue-e2e.md), code in [PR #231](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/231) (41/TEST)
- Claim: Discussion #300 · Group coordination: Discussion #297
- Requests contract: PR #178 · Realtime protocol: ADR-0003, PR #287 · Tenant guard: PR #264
- Guide for operators (41/DOC): `guides/41-spf-queue-guide.md`, to be written by the DOC role
