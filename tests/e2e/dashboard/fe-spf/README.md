# Feature 41 E2E tests: SPF queue and live status (`41/TEST`)

End-to-end and contract tests for **Feature 41** (`frontend/dashboard`). They are written
failing-first: they describe what `41/IMP` must build and fail until it exists.

## Contracts these tests follow

| Contract | Source | Used for |
|---|---|---|
| Requests API | `docs/api/requests.yaml` (Feature 30, PR #178) | `/v1/api/requests`, `SpfRequest` fields (`tenant_id`, `location_id`, `state`, ...) |
| Realtime protocol | `docs/realtime/reference/event-protocol.md` (ADR-0003, PR #287) | tickets, `subscribe`, event envelope, `resume_from`, `resync_required` |
| WebSocket handshake | `docs/api/realtime.yaml` (Feature 36, PR #193) | server-side tenant authorization |
| Tenant guard | `docs/api/common/tenant-guard.yaml` (Feature 17, PR #264) | rule G6, isolation case T9 |
| Queue behaviour | `docs/guides/fe-spf-guide.md` (Feature 41 DOC, PR #125) | sort order, filters, drawer |

Assumptions where no contract exists yet are marked `PENDING` in `contract.ts`.

## What is tested

| File | Runs against | Covers |
|---|---|---|
| `spf-queue.spec.ts` | Mocked APIs | Queue hydration and sort order; dispatch with `POST /v1/api/requests` (`CreateRequest` body, no tenant sent) and duplicate prevention; state tabs and zone search; row-to-drawer sync |
| `spf-live-status.spec.ts` | Mocked APIs | Ticket flow and subscription without a tenant identifier; live `REQUESTED -> IN_PROGRESS -> COLLECTED` with ETA, `aria-live` announcement and bucket reset; duplicate and stale events discarded; resume from the last `stream_id` with a new ticket; REST reload on `resync_required`; keyboard navigation |
| `spf-tenant-isolation.spec.ts` | **Real stack** | An event for tenant B is never delivered to a tenant A socket (with a positive control for tenant A); subscribing to a tenant B request topic is refused (T9) |

`mocks.ts` provides a Requests mock and a realtime mock that behaves like a
contract-compliant server (`hello`, `subscribed`, tickets, close codes).

## Run the mocked suites

```bash
cd tests/e2e/dashboard/fe-spf
npm ci
npx playwright install chromium
npm run typecheck
npx playwright test --list                  # 12 tests in 3 files
DASHBOARD_URL=http://localhost:3000 npm test
```

## Live isolation tests

Isolation is a server guarantee, so it is tested against a running stack. These tests are
skipped unless all of the following are set:

| Variable | Meaning |
|---|---|
| `DWMS_GATEWAY_URL` | Gateway base URL, e.g. `http://localhost:8080` |
| `DWMS_TENANT_A_TOKEN` / `DWMS_TENANT_B_TOKEN` | Access tokens of a `supervisor` in tenants A and B |
| `DWMS_TENANT_A_LOCATION_ID` / `DWMS_TENANT_B_LOCATION_ID` | A waste location in each tenant with no active request |

Use a freshly seeded stack: a location can hold only one active request (#178), so a second
run on the same data gets `409 ACTIVE_REQUEST_EXISTS`.

```bash
npm run test:isolation
```

## Expected result today

Until `41/IMP` implements `frontend/dashboard`, the mocked suites fail (no dashboard on
`DASHBOARD_URL`) and the isolation suite is skipped. That is the `SUB_MODULES.md` first
deliverable for the TEST role.

## Known gaps

- `#178` has no list endpoint; 41/IMP proposes `GET /v1/api/requests` in `docs/api/requests-list.yaml` (Discussion #300).
- No contract has a short place name; the queue shows and searches the Locations report `description` (#95).
- The prefixes differ: `#178` uses `/v1/api/...`, `#287` uses `/api/v1/realtime/...`.
- The `#287` event example uses `data.status`; these tests use `data.state`, as in `#178`.
- This suite has its own Playwright setup. It will move to the shared harness once Feature 50
  provides one.
