# Tenant guard API reference (Feature 17)

**Contract:** [`docs/api/common/tenant-guard.yaml`](../../api/common/tenant-guard.yaml), version 0.2.0 · **Owner (IMP):** TELLO KOMBOU ADRIEN NATHAN, matricule ICTU20233730, GitHub `adrien-tello` · **Status:** in review, [PR #264](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264)

The tenant guard has **no endpoints of its own**. It sits in front of every other service's
endpoints, and every service plugs it in. This page is its API: what each service must accept
and return (the HTTP contract), and the functions a service or the gateway calls (the libraries).

| You are writing… | You use… | Section |
|---|---|---|
| An OpenAPI spec for your service | The shared headers and error responses, with `$ref` | [HTTP contract](#http-contract) |
| A Python service (FastAPI, Starlette) | `dwms_tenancy` | [Python library](#python-library-dwms_tenancy) |
| The gateway (Fastify) | `@dwms/tenant-guard` | [TypeScript library](#typescript-library-dwmstenant-guard) |
| A frontend or a client | Nothing to send except the token | [What a client sends](#what-a-client-sends) |

## HTTP contract

### What a client sends

Only the access token. Never a tenant.

```http
GET /v1/api/locations/reports/r-17 HTTP/1.1
Authorization: Bearer eyJhbGciOiJSUzI1NiIsImtpZCI6Ii4uLiJ9...
```

Any `X-Tenant-Id` or `X-User-Id` the client sends is removed by the gateway (rule G1). The
tenant comes only from the token's `tenant_id` claim (ADR-0001: RS256, issuer
`dwms-auth-service`, audience `dwms-microservices`).

### What a service receives

After the gateway, every protected request carries exactly these headers:

| Header | Set by | Value | Contract component |
|---|---|---|---|
| `Authorization` | client | `Bearer <access token>`; the service verifies it again | `securitySchemes/bearerAuth` |
| `X-Tenant-Id` | gateway | The token's `tenant_id`; opaque string, for example `district-a` | `parameters/TrustedTenantId` |
| `X-User-Id` | gateway | The token's `sub` | `parameters/TrustedUserId` |
| `X-Request-Id` | client or gateway | A ULID when the client sent none, for example `01JF8Z7Q3M2K9T5R8B1C4D6E0F` | `parameters/RequestId` |

A service never trusts `X-Tenant-Id` on its own: it compares every copy with the token, and
rejects the request if any copy differs (rule G3).

### Error responses

Every refusal uses the DWMS error envelope, with `Cache-Control: no-store` and the
`X-Request-Id` header:

```json
{
  "error": {
    "code": "tenant_mismatch",
    "message": "Tenant header does not match the access token.",
    "request_id": "01JF8Z7Q3M2K9T5R8B1C4D6E0F"
  }
}
```

| HTTP | `code` | When | Extra headers | Contract component |
|---|---|---|---|---|
| 401 | `unauthorized` | No token, expired, wrong issuer or audience, signed with another key, or `alg: none` | `WWW-Authenticate: Bearer` | `responses/Unauthorized` |
| 403 | `tenant_mismatch` | An `X-Tenant-Id` copy differs from the token's tenant | | `responses/TenantMismatch` |
| 403 | `tenant_forbidden` | The request names another tenant (for example `/tenants/{id}`), or the caller's tenant does not exist | | `responses/TenantForbidden` |
| 403 | `tenant_suspended` | The caller's tenant is suspended | | `responses/TenantSuspended` |
| 404 | `not_found` | The resource does not exist **or** belongs to another tenant (same body, so nothing leaks) | | `responses/NotFoundOrOtherTenant` |
| 503 | `tenancy_unavailable` | The tenant registry could not answer; the guard fails closed | `Retry-After: 5` | `responses/TenancyUnavailable` |

The codes are listed in the schema `TenantGuardErrorCode`, and the body in `ErrorEnvelope`.

### Using the contract in your service spec

Put your spec in `docs/api/` and reference the shared components instead of copying them:

```yaml
openapi: 3.1.0
info:
  title: Requests service
  version: 0.1.0
security:
  - bearerAuth: []
paths:
  /v1/api/requests/{id}:
    get:
      summary: Read one SPF request of the caller's tenant
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
        - $ref: './common/tenant-guard.yaml#/components/parameters/TrustedTenantId'
        - $ref: './common/tenant-guard.yaml#/components/parameters/RequestId'
      responses:
        '200': { description: The request }
        '401': { $ref: './common/tenant-guard.yaml#/components/responses/Unauthorized' }
        '403': { $ref: './common/tenant-guard.yaml#/components/responses/TenantMismatch' }
        '404': { $ref: './common/tenant-guard.yaml#/components/responses/NotFoundOrOtherTenant' }
        '503': { $ref: './common/tenant-guard.yaml#/components/responses/TenancyUnavailable' }
components:
  securitySchemes:
    bearerAuth:
      $ref: './common/tenant-guard.yaml#/components/securitySchemes/bearerAuth'
```

The 17/TEST contract check (PR #320) fails when a service spec forgets the token
requirement or these responses.

### Example: the same request from two districts

Report `r-17` belongs to `district-a`.

**Citizen of district A**

```http
GET /v1/api/locations/reports/r-17
Authorization: Bearer <token with tenant_id=district-a>

HTTP/1.1 200 OK
{"id": "r-17", "tenant_id": "district-a", "fill_pct": 40}
```

**Citizen of district B**

```http
GET /v1/api/locations/reports/r-17
Authorization: Bearer <token with tenant_id=district-b>

HTTP/1.1 404 Not Found
{"error": {"code": "not_found", "message": "Resource not found.", "request_id": "01JF8Z..."}}
```

**District B, bypassing the gateway**

```http
GET /v1/api/locations/reports/r-17
Authorization: Bearer <token with tenant_id=district-b>
X-Tenant-Id: district-a

HTTP/1.1 403 Forbidden
{"error": {"code": "tenant_mismatch", "message": "Tenant header does not match the access token.", "request_id": "01JF8Z..."}}
```

## Python library: `dwms_tenancy`

Install from the repository root: `python -m pip install ./shared/tenancy/python`.
Path: `shared/tenancy/python/dwms_tenancy/`.

### `TenantGuardMiddleware`

`TenantGuardMiddleware(app, *, verifier, directory, public_paths=("/healthz",))` is ASGI middleware for any ASGI app (FastAPI, Starlette). Put it in front of your app:

```python
from dwms_tenancy import TenantGuardMiddleware, TokenVerifier

verifier = TokenVerifier.from_jwks(jwks, issuer="dwms-auth-service", audience="dwms-microservices")
app = TenantGuardMiddleware(app, verifier=verifier, directory=tenant_registry)
```

For every HTTP and WebSocket request it:

- removes client `X-Tenant-Id` / `X-User-Id`, on public paths too;
- on protected paths, runs `authenticate()`, then gives your app exactly one `X-Tenant-Id` and one
  `X-User-Id` from the token, and the caller in `scope["state"]["principal"]`;
- answers refusals itself with the envelope above; WebSockets are closed with code 4401, 4403 or
  4503. Your handlers never run for a refused request.

### `TokenVerifier`

| Member | Description |
|---|---|
| `TokenVerifier.from_jwks(jwks, *, issuer, audience)` | Build from a JWKS document (the gateway's `/.well-known/jwks.json`). |
| `verify(token) -> Principal` | Accepts RS256 only; checks the signature by `kid`, `exp`, `iss`, `aud` and the claims `sub`, `role`, `tenant_id`. Raises `TenantGuardError(401, "unauthorized")`. |

### `Principal`

The verified caller, built only from a token: `sub`, `role`, `tenant_id`, and `is_admin` (true
when `role == "admin"`).

### `TenantDirectory` (you provide it)

```python
class TenantDirectory(Protocol):
    def status(self, tenant_id: str) -> str | None: ...
```

Returns `"active"`, `"suspended"`, or `None` for an unknown tenant; raises any exception when the
registry cannot answer. Feature 15 provides the real one. It must time out after 500 ms, never
retry inside a request, cache answers for at most 30 s, and never serve an expired answer while
the registry is down.

### Functions

| Function | Returns | Raises | Rule |
|---|---|---|---|
| `authenticate(*, authorization, tenant_header, verifier, directory)` | `Principal` | 401 `unauthorized`, 403 `tenant_mismatch` / `tenant_forbidden` / `tenant_suspended`, 503 `tenancy_unavailable` | G3 |
| `tenant_scope(principal)` | The tenant to filter by; `None` **only** for admin | 403 `tenant_forbidden` if the token has no tenant | G4, G5 |
| `require_tenant(principal, target_tenant_id)` | nothing | 403 `tenant_forbidden` unless it is the caller's tenant or the caller is admin | G5 |
| `tenant_key(tenant_id, *parts)` | `"tenant:<enc(tenant_id)>:<enc(part)>..."`, percent-encoded so keys never collide | `ValueError` for a blank tenant | G6 |
| `bearer_token(authorization)` | The token from `Bearer <token>` | 401 `unauthorized` | — |
| `new_ulid()` | A new ULID string | — | G2 |

`TenantGuardError(status, code, message)` carries the HTTP status and code;
`err.envelope(request_id)` builds the JSON body.

In a handler:

```python
principal = scope["state"]["principal"]           # never read the tenant from headers
rows = repo.list_reports(tenant=tenant_scope(principal), bbox=bbox)
cache_key = tenant_key(principal.tenant_id, "viewport", bbox, str(zoom))
```

## TypeScript library: `@dwms/tenant-guard`

Path: `shared/tenancy/ts/` (pnpm). For the gateway.

### `registerTenantGuard`

`registerTenantGuard(app, verify, publicPaths = ['/healthz', '/.well-known/jwks.json'])` adds an `onRequest` hook to a Fastify instance:

```ts
import { registerTenantGuard } from '@dwms/tenant-guard';

registerTenantGuard(app, (token) => tokenService.verifyAccessToken(token), [
  '/healthz', '/.well-known/jwks.json', '/v1/api/auth/login',
]);
```

`verify` must return `{ sub, tenant_id }` from a verified token, or throw. Identity headers are
stripped on every path; on public paths nothing else happens. Refusals are answered with the
envelope, `X-Request-Id`, `Cache-Control: no-store` and, for 401, `WWW-Authenticate: Bearer`.

### Functions

| Function | Description | Rule |
|---|---|---|
| `guardRequest(headers, verify)` | The whole gateway step: strip, verify, inject. Returns `{ claims, requestId, strippedHeaders }`. | G1, G2 |
| `stripClientIdentity(headers)` | Deletes `x-tenant-id` / `x-user-id` in any letter case; returns the names removed. | G1 |
| `injectTrustedIdentity(headers, claims)` | Sets `x-tenant-id`, `x-user-id` and `x-request-id` (ULID if absent); returns the request id. | G2 |
| `bearerToken(headers)` | Reads `Authorization: Bearer <token>`, or throws `GuardError(401)`. | — |
| `errorEnvelope(err, requestId)` | Builds `{ error: { code, message, request_id } }`. | — |
| `newUlid()` | A new ULID string. | G2 |

## Versions

| Version | Change |
|---|---|
| 0.2.0 | Duplicate headers checked, identity headers removed on public paths, percent-encoded keys, ULID request ids, `tenancy_unavailable` (503) and the registry policy. |
| 0.1.0 | First contract: headers, errors, rules G1–G7, cases T1–T11. |

## Related

- [Tenant isolation guard (Feature 17)](tenant-isolation.md): how the guard works, and how to run the tests.
- [Tenancy overview](../index.md)
