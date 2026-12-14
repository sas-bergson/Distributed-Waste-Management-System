# Feature 42: admin and analytics UI tests

**Author:** Egbe Michel Tambe (Feature 42, TEST) · **Suite:** `tests/e2e/dashboard/fe-admin/` · **Status:** failing-first · **Last updated:** 2026-12-14

These end-to-end tests describe what the dashboard's admin pages must do:

- an admin manages the members of **their own** district
- only a platform admin can suspend, reactivate or delete a district
- other roles can look but not change
- analytics show the waste picture without leaking another district's figures

They are written before the pages exist, so they currently fail. That is deliberate: they
are the target for Feature 42's implementation.

!!! info "Status: failing-first"
    All 16 tests fail today with `ERR_CONNECTION_REFUSED`, because the admin pages of
    `frontend/dashboard` are not built yet.

## What is tested

### Members (`admin-members.spec.ts`)

| Behaviour | Expected |
|---|---|
| Admin opens the members page | Members of their own tenant only; the tenant id comes from `/me/memberships` |
| Identity headers | The browser never sends `X-Tenant-Id` or `X-User-Id` (set by the gateway only) |
| Admin changes a role | One `PATCH` whose body is exactly `{ "role": … }`; the row updates |
| Demote the last admin | Refused with `409`; an error is shown and the role stays `admin` |
| Non-admin member | Sees the list read-only; no `PATCH`, `POST` or `DELETE` is ever sent |
| Citizen | "Access denied"; no member data is requested at all |

### Tenants (`admin-tenants.spec.ts`)

| Behaviour | Expected |
|---|---|
| District admin opens the tenants page | Only their own district; no suspend, reactivate or delete buttons |
| District admin renames their district | One `PATCH` with `name`, never `status` |
| Platform admin suspends, then reactivates | `POST …/suspend` with `{ "reason" }`, then `POST …/reactivate`; never via `PATCH` |
| Delete | Offered only for a suspended district, sent only after confirmation; the district stays listed as `deleted` |
| Someone else changed it first (`409 tenant_conflict`) | An error is shown and the list reloads with the real status |
| Operator or citizen | "Access denied"; no tenant data is requested |

The district lifecycle the tests follow:

```mermaid
stateDiagram-v2
    [*] --> active: create
    active --> suspended: POST /suspend
    suspended --> active: POST /reactivate
    suspended --> deleted: DELETE (soft)
    deleted --> [*]
```

### Analytics (`admin-analytics.spec.ts`)

| Behaviour | Expected |
|---|---|
| Summary | Location counts for every palette bucket (`empty` … `overflow`, `unknown`), overflow share (7.5 %), data age |
| Non-admin | Never sends `tenant_id`; no tenant picker is shown |
| Admin (T10) | Can pick another district; the request carries that `tenant_id` |
| Forbidden role (`403`) | A clear "access denied" message instead of empty charts |
| Outage (`503`) | A retry button that loads the figures on the next try |

## Who may do what

The tests encode these rules from the RBAC contract (#174), the tenant contract (#311) and the tenant guard (#264):

```mermaid
flowchart TD
    U["Signed-in user"] --> R{"Role in the tenant<br/>(/me/memberships)"}
    R -->|platform admin| P["All districts<br/>Suspend, reactivate, delete"]
    R -->|admin| A["Read members<br/>Change roles<br/>Rename own district<br/>Analytics, any district (T10)"]
    R -->|operator| O["Read members<br/>Analytics, own district"]
    R -->|field_agent| F["Read members<br/>Analytics refused (403)"]
    R -->|citizen| C["Access denied"]
    A --> G["Never below one admin (409)"]
```

## How to run it

**Before you start:** Node.js 20+, and the dashboard running locally.

```bash
cd tests/e2e/dashboard/fe-admin
npm ci
npx playwright install chromium
npm run typecheck                            # no TypeScript errors
npx playwright test --list                   # 16 tests in 3 files
DASHBOARD_URL=http://localhost:3000 npm test
```

## Expected result today

| Check | Result | Reason |
|---|---|---|
| Type check | Passes | |
| Members, tenants, analytics | **Fail**: `ERR_CONNECTION_REFUSED` | No dashboard on `DASHBOARD_URL` yet |
| Mocks | Checked separately against a minimal client | The last-admin rule, role change, tenant scope and lifecycle (including `409 tenant_conflict`), retry sequence and `tenant_id` echo behave like the contracts |

## Contracts and known gaps

| Contract | Source |
|---|---|
| RBAC and membership | [PR #174](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/174) |
| Waste-volume analytics | [PR #149](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/149) |
| Tenant guard (G1, G4, G7, T10) | [PR #264](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264) |
| Tenant CRUD (Feature 15) | [PR #311](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/311) |
| Palette bucket ids | [PR #243](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/243) |

Open questions:

1. Role names: `operator` (#174) or `supervisor` (#178, #149)? Tracked in #197; the tests use #174.
2. Prefixes: `/v1/api/…` (#174) vs `/api/v1/…` (#149).
3. The admin page routes are not specified; the tests assume `/admin/members` and `/admin/analytics`.
4. No platform-admin role exists in #174 yet (#197); the tests call it `platform_admin`.
5. The tenants page route is assumed to be `/admin/tenants`; creating a district is not tested.
