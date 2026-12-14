# Feature 36 tests: WebSocket hub (`36/TEST`)

**Author:** MALOUM BRICE HAROLD (GitHub: Kernel-X0, ICTU20251263), Software Engineering,
ICT University. Claim: Discussion #327.

Black-box tests for the `realtime` service. They talk to a running hub through the gateway,
like a browser would, and are written **failing-first**: they describe what `36/IMP` must
build and fail until it exists.

## What they follow

| Contract | Source | Used for |
|---|---|---|
| Protocol page | `docs/realtime/reference/event-protocol.md` (ADR-0003, PR #287, branch `docs/obj3/ws-adr`) | endpoints, message types, close codes, limits, the 17 acceptance scenarios |
| WebSocket handshake | `docs/api/realtime.yaml` (Feature 36, PR #193) | the `/healthz` and upgrade contract |
| Tenant guard | `docs/api/common/tenant-guard.yaml` (Feature 17, PR #264) | case T9 and rule G6 |

Every constant that comes from those pages is in `contract.ts`. If the contract changes, that
is the file to edit.

## Scenarios covered

Numbers are the scenarios of the protocol page.

| # | File | Needs |
|---|---|---|
| 1 | `handshake.spec.ts`: no ticket, unknown ticket, malformed tickets and the ticket endpoint without a valid Bearer token are refused with HTTP `401` before the upgrade | nothing |
| 1 (expired) | `handshake.spec.ts`: an expired ticket gets `401` | token A, `DWMS_SLOW=1` |
| 2, 3, 4 | `handshake.spec.ts`: single use, refused origin (with a control), `hello` within 1 s, `426` without `Upgrade` | token A |
| 6, 12, 13 | `protocol.spec.ts`: `unknown_topic` keeps the connection open; invalid JSON, a binary frame, unknown `v` and oversize frames all close with `4400`; the 6th connection gets `429`; a burst closes with `4429` | token A |
| 5 (partly), T9 | `tenant-isolation.spec.ts`: an unknown request topic answers `unknown_topic`, and **a real request created in tenant B** gets exactly the same reply as an id that does not exist (needs `DWMS_TENANT_B_LOCATION_ID`); a client cannot name a tenant in a topic or in `subscribe`; `hello` does not reveal other tenants | token A (B for the two-tenant case) |
| 17 | `health.spec.ts`: `GET /healthz` (liveness) and `GET /readyz` (readiness, proposed in ADR-0003) | nothing |

### Not testable yet (shown as `todo` in the report)

| # | Why |
|---|---|
| 5 (event delivery), 7 | Need a development event publisher; the protocol page lists this as a known gap. The isolation test is designed with a positive control (tenant A's own event must arrive first) so it cannot pass when nothing is delivered. |
| 6 (`forbidden_topic`) | No topic is denied to a role yet. |
| 10, 11 | Need a short-lived token and a second token. |
| 14 | Needs a publisher that can flood a topic. |
| 8, 9, 15, 16 | Replay, retention and replicas: Feature 37 (`test/obj3/reconnect`). |

## Run

```bash
cd tests/e2e/realtime/ws-hub
pnpm install --frozen-lockfile
pnpm run typecheck
pnpm test
```

The repository uses pnpm (CONTRIBUTING.md). `pnpm-workspace.yaml` only records that the
`esbuild` install script is not needed.

| Variable | Default | Meaning |
|---|---|---|
| `DWMS_GATEWAY_URL` | `http://localhost:8080` | Where tickets and the WebSocket are reached |
| `DWMS_REALTIME_URL` | `http://localhost:8004` | Direct address, used only for `/healthz` |
| `DWMS_TENANT_A_TOKEN` | none | Access token of a user in tenant A. Without it the credentialed suites are skipped |
| `DWMS_TENANT_B_TOKEN` | none | Access token of a user in tenant B (two-tenant cases) |
| `DWMS_TENANT_B_LOCATION_ID` | none | A waste location of tenant B with no active request (a location holds one, PR #178). Same variable as the Feature 41 suite; use a freshly seeded stack |
| `DWMS_TENANT_B_ID` | `district-douala-01` | A tenant id the tests try to name from tenant A |
| `DWMS_SLOW` | unset | `1` also runs the test that waits for a ticket to expire (about 32 s) |

Never commit a token. The prefix of the public paths is a single constant in `contract.ts`.

## Expected result today

There is no hub yet, so the tests that need no credentials fail with `hub not reachable`
(9 failures); the credentialed ones are skipped and the rest are `todo`. That is the first
deliverable of the TEST role in `SUB_MODULES.md`.

To check that the tests themselves are right, they were also run against a small throwaway
server written to follow the protocol page (not committed): with it, all 31 runnable tests
pass. A real hub has to do the same.

## Known gaps

- The public prefix is not settled: `/api/v1` for the realtime paths here, `/v1/api` in PR #178 and PR #264 (used to create a request).
- A refused ticket is an HTTP `401` before the upgrade, not a close code `4401`. `4401` applies
  to an established session that expires.
- The limits are the provisional defaults of the page and have not been load tested.
