# Tenant isolation test plan (Feature 17, TEST)

**Owner (TEST):** @theevven · **Implementation:** @adrien-tello, @jeremie-jt11 (PR #264) · **Branch:** `test/obj3/<Your_Name>/tenant-leak` → `test/obj3/tenant-leak` · **Status:** draft

## Purpose

Prove, on every pull request, that one district can never read, change or even detect another district's data, and that a client can never choose its own tenant. The catalogue makes this the one module whose main deliverable is a test suite that must pass: if it fails, no DWMS deployment is safe to host several tenants.

## What is tested

| Part | Code | Rules |
|------|------|-------|
| Gateway guard: strip client identity headers, set trusted ones | `shared/tenancy/ts/` | G1, G2 |
| Service guard: token check, header check, tenant status, scoping helpers | `shared/tenancy/python/dwms_tenancy/` | G3–G7 |
| Every service spec in `docs/api/` | the OpenAPI files | contract use |
| Each resource service, once merged (Locations #95, Requests #178, Realtime #193) | the services | G4, G6, G7 |

Rules G1–G7 and the minimum cases T1–T11 are defined in `docs/api/common/tenant-guard.yaml`.

## Test levels

```mermaid
flowchart LR
    U["1. Unit tests<br/>guard functions"] --> E["2. Isolation suite<br/>T1–T17, lab service"]
    E --> C["3. Contract check<br/>every docs/api spec"]
    C --> R["4. Real services<br/>same cases, when merged"]
```

| Level | Where | Status |
|-------|-------|--------|
| 1. Unit tests of the guard | `shared/tenancy/python/tests`, `shared/tenancy/ts/test` | done in #264 (46 Python, 13 TypeScript) |
| 2. End-to-end isolation suite against the lab service | `tests/tenant-isolation/test_isolation_e2e.py` | T1–T11 done in #264; T12–T17 are this PR |
| 3. Contract check of every service spec | `tests/tenant-isolation/test_contract_conformance.py` | this PR |
| 4. Same cases against the real services | `tests/tenant-isolation/` fixtures | when #95, #178, #193 and #98 merge |

## Test environment

- **Tenants** (mock Feature 15 registry): `district-a` and `district-b` (active), `district-suspended` (suspended).
- **Users:** one citizen per tenant, one admin (home tenant `district-a`), one citizen of the suspended tenant.
- **Tokens:** RS256 from the lab's mock issuer (`tests/tenant-isolation/lab/mock_issuer.py`), ADR-0001 claims, a new key on every run. Nothing is written to disk.
- **Data:** one report per tenant in the same area (`akwa`), so any list that forgets the tenant filter returns both.
- **Two routes for every case:** through the gateway hop, and directly against the service (an attacker who bypasses the gateway). T4 is gateway-only, T5 is direct-only.

## Existing cases (T1–T11, in #264)

| Case | Attack | Expected | Rule |
|------|--------|----------|------|
| T1 | A reads B's resource by id | 404, same body as a missing id | G4, G7 |
| T2 | A lists an area that also holds B's data | only A's data | G4 |
| T3 | A updates or deletes B's resource | 404, B's resource unchanged | G4 |
| T4 | A's token plus `X-Tenant-Id: B`, through the gateway | handled as A | G1, G2 |
| T5 | Same, sent directly to the service, also with a duplicated header | 403 `tenant_mismatch` | G3 |
| T6 | No token, expired token, token signed with another key | 401 | G2, G3 |
| T7 | A asks for a cached answer B just filled | only A's data | G6 |
| T8 | A reuses B's idempotency key | processed for A | G6 |
| T9 | A subscribes to B's realtime channel | refused (close 4403) | G6 |
| T10 | Admin reads A's and B's data | allowed, the only exception | G5 |
| T11 | A user of a suspended tenant calls any endpoint | 403 `tenant_suspended` | G2 |

The tester owns and extends these cases rather than rewriting them: keep them passing, and move them onto the real services (level 4).

## New cases for this PR (T12–T17)

Add each case to `CASES` in `test_isolation_e2e.py` (and to `x-isolation-cases` in the contract), on both routes unless stated otherwise.

| Case | Attack | Expected | Rule |
|------|--------|----------|------|
| T12 | `X-TENANT-ID: district-b` (upper case) or `X-Tenant-Id: " district-b "` (spaces) sent directly | 403 `tenant_mismatch`; through the gateway: handled as A | G1, G3 |
| T13 | Token whose `tenant_id` does not exist in the registry | 403 `tenant_forbidden`, never reaches the service | G2 |
| T14 | Admin whose own tenant is suspended | 403 `tenant_suspended` (admin is not above suspension) | G2, G5 |
| T15 | Tenant ids containing `:` or `%` (for example `a:b` and `a`) share a cache or idempotency key | never the same key, never the other's answer | G6 |
| T16 | A triggers every error it can (404, 403, 409, 422) on B's resources | no error message, header or body contains `district-b`, B's ids or B's data | G7 |
| T17 | A pages through a list (cursor / next) | every page holds only A's data; a cursor taken from B's listing returns 404 or an empty page for A | G4, G7 |

For T16, add a helper that searches every response from A for the strings `district-b` and B's report id, and fails if one appears.

## Leak detection: prove each case can fail

A test that cannot fail proves nothing. The lab service has a `Faults` switch (`tests/tenant-isolation/lab/reports_service.py`) that turns on one classic bug at a time. Every leak case must report the bug it targets:

| Case | Fault that must make it fail |
|------|------------------------------|
| T1 | `unscoped_get`, `reveal_other_tenant` |
| T2 | `unscoped_list` |
| T3 | `unscoped_write` |
| T7 | `shared_cache_key` |
| T8 | `shared_idempotency_key` |
| T9 | `open_channels` |
| T16 (new) | add `error_names_tenant` (an error message that includes the resource's tenant) |
| T17 (new) | add `unscoped_cursor` (pagination that ignores the tenant) |

Add the two new faults to `Faults` and to the `LEAKS` list in the suite.

## Contract check (level 3)

`test_contract_conformance.py` reads every `docs/api/*.yaml` (except `common/`) and fails when an operation that returns tenant data:

- has no `bearerAuth` security requirement;
- does not reference the shared responses for 401 (`Unauthorized`), 403 (`TenantMismatch` or `TenantForbidden`) and, for a single resource, 404 (`NotFoundOrOtherTenant`);
- takes a `tenant_id` from the client (a query, path or body field) without being an admin-only operation.

Allow a short, explicit list of public operations (`/healthz`, login, JWKS) in the test file, with a one-line reason for each. This check needs no running service, so it works today and catches a spec that forgets tenancy before any code is written.

## How to run

Before you start: Python 3.11 or later, Node 22 and pnpm.

```bash
# from the repository root
python -m pip install "./shared/tenancy/python[test]"
python -m pytest shared/tenancy/python/tests -q     # level 1
python -m pytest tests/tenant-isolation -v           # levels 2 and 3

cd shared/tenancy/ts
pnpm install --frozen-lockfile
pnpm test && pnpm run typecheck                      # level 1, gateway
```

CI runs the same commands on every pull request that touches the guard, the contract or the suite (`.github/workflows/tenant-isolation.yml`).

## Pass criteria

- Every case passes on both routes.
- Every fault in the leak-detection table makes its case fail.
- The contract check passes for every spec in `docs/api/`, or the spec's owner has an open issue linked in the allow list.
- A failure blocks the merge. It is never skipped or marked "expected to fail".

## Moving to the real services (level 4)

When a service merges, add a fixture that builds the real app (or calls it over HTTP in docker compose) next to the lab one, and run the same `CASES` against it. The cases do not change; only the fixture does. Order: gateway (#98), then Locations (#95), Requests (#178), Realtime (#193). Use the real Feature 15 registry once it is merged.

## Risks and open questions

- The tenant id format is not decided yet (Feature 15). The cases treat it as an opaque string; T15 checks that the key encoding survives any format.
- Error-code casing (snake_case in the guard, UPPER_SNAKE in ADR-0004) is still open. T16 checks content, not casing, so it does not depend on that decision.
- Until the real services merge, levels 2 and 3 prove the guard and the specs, not the services themselves.

## Related

- Contract: `docs/api/common/tenant-guard.yaml`
- Implementation and suite: PR #264
- Feature 17 reference page: `docs/tenancy/reference/tenant-isolation.md`
- Claim: Discussion #113 (`claim: 17/TEST by theevven`)
