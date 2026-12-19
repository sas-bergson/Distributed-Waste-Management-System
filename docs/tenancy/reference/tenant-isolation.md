# Tenant isolation guard (Feature 17)

**Service:** shared by the gateway and every service · **Owner (IMP):** TELLO KOMBOU ADRIEN NATHAN, matricule ICTU20233730, GitHub `adrien-tello` · **Status:** in review, [PR #264](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264)

## Purpose

The guard keeps every district's data separate. The gateway takes the tenant from the verified
access token, never from the client. Every service checks the token again, refuses a request
whose tenant header disagrees, and scopes every query, cache key, idempotency key and realtime
channel by tenant. A CI suite proves it on every pull request.

!!! warning "Security-critical"
    The catalogue marks Feature 17 as the one module whose main deliverable is a test that must
    pass. If the isolation suite fails, no DWMS deployment is safe to host several tenants.

## Where it fits

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway (G1, G2)
    participant S as Service + guard (G3–G7)
    participant R as Tenant registry (Feature 15)
    C->>G: request + Bearer token (+ a spoofed X-Tenant-Id)
    G->>G: strip X-Tenant-Id / X-User-Id, verify token
    G->>S: X-Tenant-Id, X-User-Id from the token, X-Request-Id
    S->>S: verify token again, every X-Tenant-Id copy = token tenant?
    S->>R: is the tenant active?
    R-->>S: active / suspended / unknown
    S-->>C: data of the caller's tenant only
```

| Part | Code | Rules |
|---|---|---|
| Gateway: strip client identity headers, set trusted ones | `shared/tenancy/ts/src/tenant-headers.ts` | G1, G2 |
| Services: token check, header check, tenant status, scoping helpers | `shared/tenancy/python/dwms_tenancy/` | G3–G7 |
| Isolation suite and lab | `tests/tenant-isolation/` | T1–T11 |

## Rules

| Rule | Who | Requirement |
|---|---|---|
| G1 | gateway, and every service as defence in depth | Remove client-sent `X-Tenant-Id` and `X-User-Id` on every path, public ones included. |
| G2 | gateway | After verifying the token, set `X-Tenant-Id` and `X-User-Id` from its claims, and an `X-Request-Id` (a ULID when absent). |
| G3 | every service | Verify the token again. If any copy of `X-Tenant-Id` differs from the token's tenant, answer `403 tenant_mismatch`. |
| G4 | every service | Scope every read and write by the caller's tenant: lists, search, bounding boxes, counts, exports. |
| G5 | every service | Only `admin` may cross tenants, and only through one explicit check. |
| G6 | every service | Cache keys, idempotency keys, rate limits and realtime channels include the tenant. |
| G7 | every service | Another tenant's resource answers exactly like a missing one (`404 not_found`). |

## API

The guard adds no endpoints. It defines the shared headers, errors and rules that every service
spec references, and the libraries that services and the gateway call. The full reference, with
examples, is on the [tenant guard API reference](tenant-guard-api.md) page. The contract itself:

<swagger-ui src="../../api/common/tenant-guard.yaml"/>

A service spec reuses them with a relative `$ref`, for example
`$ref: './common/tenant-guard.yaml#/components/responses/TenantMismatch'`.

## Using it in a service

### Python service (ASGI)

```python
from dwms_tenancy import TenantGuardMiddleware, TokenVerifier, tenant_key, tenant_scope

verifier = TokenVerifier.from_jwks(jwks, issuer="dwms-auth-service", audience="dwms-microservices")
app = TenantGuardMiddleware(app, verifier=verifier, directory=tenant_registry)

# in a handler
principal = scope["state"]["principal"]   # never read the tenant from headers
tenant = tenant_scope(principal)          # None only for admin
key = tenant_key(principal.tenant_id, "viewport", bbox, str(zoom))
```

### Gateway (Fastify)

```ts
import { registerTenantGuard } from '@dwms/tenant-guard';

registerTenantGuard(app, (token) => tokenService.verifyAccessToken(token));
```

## Tenant registry lookups

Every protected request asks the Feature 15 registry whether the caller's tenant is active. The
guard **fails closed**: if the registry cannot answer, the request is refused with
`503 tenancy_unavailable` and `Retry-After: 5`, and never reaches the service.

| Setting | Value |
|---|---|
| Timeout per lookup | 500 ms, then 503 |
| Retries inside the request | none |
| Cache for `active`, `suspended` and unknown answers | up to 30 s, keyed by `tenant_id` |
| Stale answers while the registry is down | never served |

A suspension therefore takes effect everywhere within 30 seconds. These values are the contract
for every registry client and are to be confirmed with Feature 15
([Tenant CRUD documentation, PR #322](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/322)).

## Data model

N/A. The guard stores nothing. It reads the tenant's status from the Feature 15 registry
through a small interface (`status(tenant_id)` returns `active`, `suspended`, or nothing for an
unknown tenant). Until Feature 15 is merged, the lab uses a mock with three tenants:
`district-a`, `district-b` and `district-suspended`.

## Configuration

| Setting | Where | Meaning |
|---|---|---|
| JWKS | `TokenVerifier.from_jwks(...)` | The gateway's public keys (`/.well-known/jwks.json`). Only RS256 is accepted. |
| Issuer / audience | `issuer=`, `audience=` | `dwms-auth-service` and `dwms-microservices` (ADR-0001). |
| Public paths | `public_paths=` | Paths served without a token. Default: `/healthz`. Identity headers are still removed there. |

## Errors

All errors use the DWMS envelope `{"error": {"code", "message", "request_id"}}` and
`Cache-Control: no-store`.

| Code | HTTP status | When |
|---|---|---|
| `unauthorized` | 401 | No token, an expired token, a token signed with another key, or `alg: none` |
| `tenant_mismatch` | 403 | Any `X-Tenant-Id` copy differs from the token's tenant (request bypassed the gateway) |
| `tenant_forbidden` | 403 | The request names another tenant, or the caller's tenant does not exist |
| `tenant_suspended` | 403 | The caller's tenant is suspended |
| `not_found` | 404 | The resource does not exist **or** belongs to another tenant (same body) |
| `tenancy_unavailable` | 503 | The tenant registry cannot answer; the guard fails closed (`Retry-After: 5`) |

## Run and test locally

Before you start: Python 3.11 or later, Node 22 and pnpm.

```bash
# from the repository root
python -m pip install "./shared/tenancy/python[test]"
python -m pytest shared/tenancy/python/tests        # guard unit tests
python -m pytest tests/tenant-isolation -v          # isolation suite T1–T11

cd shared/tenancy/ts
pnpm install --frozen-lockfile
pnpm test && pnpm run typecheck
```

Verify: every test passes. CI runs the same commands on every pull request that touches the
guard, the contract or the suite (`.github/workflows/tenant-isolation.yml`).

### What the isolation suite proves

Each case runs **through the gateway** and **directly against the service** (as an attacker who
bypasses the gateway would):

| Case | Attack | Expected |
|---|---|---|
| T1 | A reads B's resource by id | 404, same body as a missing id |
| T2 | A lists an area that also holds B's data | only A's data |
| T3 | A updates or deletes B's resource | 404, B's resource unchanged |
| T4 | A's token plus `X-Tenant-Id: B` through the gateway | handled as A |
| T5 | Same, sent directly to the service, also with a duplicated header | 403 `tenant_mismatch` |
| T6 | No token, expired token, token signed with another key | 401 |
| T7 | A asks for a cached answer B just filled | only A's data |
| T8 | A reuses B's idempotency key | processed for A |
| T9 | A subscribes to B's realtime channel | refused (close code 4403) |
| T10 | Admin reads A's and B's data | allowed, the only exception |
| T11 | A user of a suspended tenant calls any endpoint | 403 `tenant_suspended` |

The suite also switches on one classic bug at a time in the lab service (missing tenant filter,
shared cache key, shared idempotency key, open realtime channel, a 403 that reveals the id
exists) and checks that the matching case fails. A test that cannot fail proves nothing.

## Limits and known gaps

- The real gateway (Feature 12; the first PR, #98, was closed) and tenant registry (Feature 15) are not merged yet. The
  suite runs against lab stand-ins: a mock RS256 issuer, a mock registry, a gateway hop that
  performs the same steps as the TypeScript module, and a small tenant-scoped service.
- When Locations, Requests and Realtime merge, Feature 17 TEST (`test/obj3/tenant-leak`) points
  the same cases at those services.
- Open decisions owned by other features: the `tenant_id` format (Feature 15; the guard treats
  it as opaque) and the final role names (Features 12 and 16; the guard only relies on `admin`).
- The error-code casing (snake_case here, UPPER_SNAKE in ADR-0004) still needs one project-wide
  decision.

## Related

- Contract: [`docs/api/common/tenant-guard.yaml`](../../api/common/tenant-guard.yaml)
- Test plan and evidence (17/TEST): [PR #320](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/320), page `docs/tenancy/reference/tenant-isolation-tests.md`
- Pull request: [#264](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264)
- Claim: [Discussion #111](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/111)
- [Tenancy overview](../index.md)
