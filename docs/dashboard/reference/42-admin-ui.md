# Admin and analytics UI (Feature 42)

**Service:** `frontend/dashboard` · **Owner (IMP):** YEMELI TANE LOIC DIVINE (@Yemel-art), matricule ICTU20233882 · **Status:** draft (code in review) · **Last updated:** 2026-12-16

!!! info "Status: draft"
    The code is in `frontend/dashboard/src/features/admin/`, in the same pull request as this
    page. It builds on the dashboard of Feature 40
    ([PR #348](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/348)).
    None of the services it calls is merged yet, so the pages follow the contracts in review
    and run against a mock back end (`pnpm dev:mock`). They are pinned by the 42/TEST suite
    ([PR #305](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/305)),
    which passes against this code.

## Purpose

Three pages of the operations dashboard for the people who run a district:

| Page | Route | What it does | Who can open it |
|---|---|---|---|
| Members and roles | `/admin/members` | Lists the members of the caller's district and lets an admin change a member's role. | `admin`, `platform_admin` (edit); `operator` / `supervisor` (read only) |
| Districts | `/admin/tenants` | Shows districts (tenants). A district admin renames their own; a platform admin also suspends, reactivates and deletes them. | `admin`, `platform_admin` |
| Waste volume | `/admin/analytics` | Shows locations and reports per waste-amount bucket, the overflow share and how fresh the figures are. An admin can pick another district. | `operator` / `supervisor`, `admin`, `platform_admin` |

Any other role (`field_agent`, `reporter`, `citizen`, or an unknown role) sees
**Access denied**, and the page then asks the server for nothing else.

## Where it fits

```mermaid
flowchart LR
  Browser["Dashboard<br/>/admin/*"] -->|HTTPS + cookie| GW[Gateway]
  GW -->|"/v1/api/me/memberships<br/>/v1/api/tenants/{id}/members"| RBAC["RBAC & membership<br/>(Feature 16)"]
  GW -->|"/v1/api/tenants/..."| TEN["Tenant CRUD<br/>(Feature 15)"]
  GW -->|"/api/v1/analytics/volume/summary"| AN["analytics<br/>(Feature 45)"]
```

The dashboard talks only to the gateway. It never sends `X-Tenant-Id` or `X-User-Id`: the
gateway sets them from the token (tenant guard rule G1, Feature 17). The district used in
every URL comes from `GET /v1/api/me/memberships`, never from something typed in the page.

## API

Feature 42 adds no endpoint. It consumes these contracts, all still in review:

| Contract | Pull request | Calls made |
|---|---|---|
| RBAC and membership (Feature 16), `.github/doc/api/gateway.yaml` | [#174](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/174) | `GET /v1/api/me/memberships`, `GET /v1/api/tenants/{tenantId}/members`, `PATCH /v1/api/tenants/{tenantId}/members/{userId}` with `{ "role" }` only |
| Tenant CRUD (Feature 15), `docs/api/tenants.yaml` v0.2.0 | [#311](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/311) | `GET /v1/api/tenants`, `PATCH /v1/api/tenants/{id}` with `{ "name" }` (never `status`), `POST .../suspend` with an optional `{ "reason" }`, `POST .../reactivate`, `DELETE /v1/api/tenants/{id}` |
| Waste-volume analytics (Feature 45), `docs/api/analytics.yaml` | [#149](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/149) | `GET /api/v1/analytics/volume/summary`, with `tenant_id` only when an admin picks another district |
| Tenant guard (Feature 17), `docs/api/common/tenant-guard.yaml` | [#264](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264) | Rules G1 (no client identity headers) and T10 (an admin may read another district) |

Behaviour the contracts do not show:

- **Pagination.** Lists use the `{ items, next_cursor }` envelope; the dashboard follows
  `next_cursor` (up to 20 pages) and shows everything in one table.
- **Last admin.** Demoting the only admin of a district returns `409 last_admin`. The page
  shows "A district must always keep at least one admin." and the role stays as it was.
- **Lifecycle.** Suspend is offered for an `active` district, reactivate and delete for a
  `suspended` one, nothing for a `deleted` one. Suspend and delete ask for confirmation;
  reactivate does not, because it is the safe direction.
- **Conflicts.** A `409 tenant_conflict` (another admin changed the district first) or a `404`
  shows an error and reloads the list, so the page shows the real status.
- **Analytics freshness.** Every response has `data_as_of`; the page shows it as
  "Data as of …", because analytics can lag behind the live map. Answers are kept for 60 s,
  as the contract allows.
- **No automatic retry.** A failed read shows the error and a **Retry** button instead of
  retrying silently, so a `503` from analytics is visible to the operator.

## Data model

The dashboard stores nothing. It keeps the server's answers in the TanStack Query cache
(keys `['admin', 'me']`, `['admin', 'members', tenantId]`, `['admin', 'tenants']`,
`['admin', 'volume-summary', tenantId | 'own']`) and updates them with the server's
answer after each change.

Rights are computed in `src/features/admin/roles.ts` from the caller's role, with the same
rules the services apply, so the page never offers an action the server would refuse:

| Right | `platform_admin` | `admin` | `operator` / `supervisor` | other roles |
|---|---|---|---|---|
| Read members | yes | yes | yes | no |
| Change a role | yes | yes | no | no |
| Open districts | all | own | no | no |
| Rename a district | any | own | no | no |
| Suspend, reactivate, delete | yes | no | no | no |
| Read analytics | yes | yes | yes | no |
| Pick another district in analytics | yes | yes | no | no |

When a user has several memberships, the pages act with the one that has the most rights.

## Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `VITE_API_BASE_URL` | no | empty (same origin) | Gateway address, shared with Feature 40. |
| `VITE_DASHBOARD_PORT` | no | `3000` | Port of the development server. |
| `--mode mock` (`pnpm dev:mock`) | no | off | Uses the in-browser mock back end of `src/features/admin/mock.ts` instead of the gateway. Add `?role=operator` (or `admin`, `citizen`, ...) to the address to try another role; the default is `platform_admin`. |

## Errors

| Code | HTTP status | What the page shows |
|---|---|---|
| (network) | none | "The server could not be reached." and **Retry** |
| any | 401 | "Your session has ended. Sign in again to continue." |
| `forbidden`, `tenant_forbidden`, `FORBIDDEN` | 403 | **Access denied** (analytics) or "Your role does not allow this action." |
| `not_found`, `tenant_not_found` | 404 | "This item no longer exists." and the list is reloaded |
| `last_admin` | 409 | "A district must always keep at least one admin." |
| `tenant_conflict` | 409 | "Someone else changed this district first." and the list is reloaded |
| `validation_error`, `invalid_role` | 400, 422 | "The server refused these values." |
| `rate_limited` | 429 | "Too many requests. Wait a moment and try again." |
| `SERVICE_UNAVAILABLE` | 503 | "The analytics service is not available right now." and **Retry** |

Every message exists in English and French.

## Run and test locally

```bash
cd frontend/dashboard
pnpm install
pnpm dev:mock          # http://localhost:3000/admin/members, no back end needed
pnpm test              # unit tests (Vitest), including src/features/admin/
pnpm typecheck && pnpm lint
```

End-to-end tests of the 42/TEST role (PR #305), against the development server:

```bash
cd frontend/dashboard && pnpm dev                   # terminal 1
cd tests/e2e/dashboard/fe-admin                      # terminal 2
npm ci && npx playwright install chromium
DASHBOARD_URL=http://localhost:3000 npm test         # 16 tests
```

## Limits and known gaps

- **Role names are not settled** (Discussion #172): the RBAC contract (#174) uses `operator`,
  ADR-0001 and analytics (#149) use `supervisor`. Both are accepted at the same level. The
  role picker offers the enum of #174.
- **`platform_admin` is provisional.** Tenant CRUD (#311) needs a platform-level admin that
  #174 does not define yet; the name follows the 42/TEST suite and lives in one constant.
- **Two path prefixes:** `/v1/api/...` (#174, #311) and `/api/v1/...` (#149).
- **District list for a district admin.** Analytics lets an admin read another district, but
  `GET /v1/api/tenants` only returns their own. Until that is settled, the picker adds the
  fictional development districts of `src/features/admin/districts.ts`.
- **Deep links in production.** The routes are real paths, so the static host must answer
  `/admin/*` with `index.html`, and the build needs an absolute `base` for nested routes
  (Feature 40 builds with `base: './'`). To be settled with the CDN feature (Feature 7).
- **Not built yet:** adding or removing members, creating a district, the analytics time
  series and heatmap (`/volume/timeseries`, `/volume/areas`).

## Related

- Claim: [Discussion #175](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/175)
- Tests (42/TEST): [PR #305](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/305)
- User guide (42/DOC): [PR #332](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/332)
- Dashboard scaffold (Feature 40): [PR #348](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/348)
