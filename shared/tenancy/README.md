# Shared tenant guard (Feature 17)

Implements the contract in [`docs/api/common/tenant-guard.yaml`](../../docs/api/common/tenant-guard.yaml):
one district must never see or change another district's data, and a client can never
choose its own tenant.

| Part | Where | Rules |
|---|---|---|
| Gateway: strip client `X-Tenant-Id` / `X-User-Id`, set them from the verified token | `ts/src/tenant-headers.ts` | G1, G2 |
| Services: re-verify the token, reject a mismatching header, refuse suspended tenants, scope queries and keys by tenant | `python/dwms_tenancy/` | G3–G7 |
| Lab: mocks of Feature 12 (RS256 issuer + JWKS) and Feature 15 (tenant registry), a gateway hop and a tenant-scoped reports service | `../../tests/tenant-isolation/lab/` | — |
| Isolation suite: cases T1–T11, through the gateway and directly, plus leak detection | `../../tests/tenant-isolation/test_isolation_e2e.py` | G1–G7 |

Features 12 and 15 are not merged yet, so the guard is built and tested against the lab
mocks, as the maintainer asked in #111. When they land, only the inputs change: the
gateway's JWKS replaces `MockIssuer.jwks()`, and the Feature 15 API replaces
`MockTenantDirectory`.

## Using it in a Python service

```python
from dwms_tenancy import TenantGuardMiddleware, TokenVerifier, tenant_scope, tenant_key

verifier = TokenVerifier.from_jwks(jwks, issuer="dwms-auth-service", audience="dwms-microservices")
app = TenantGuardMiddleware(app, verifier=verifier, directory=tenant_directory)

# in a handler
principal = request.scope["state"]["principal"]
scope = tenant_scope(principal)              # None only for admin
cache = tenant_key(principal.tenant_id, "viewport", bbox, str(zoom))
```

What the middleware guarantees to your handlers:

- client-sent `X-Tenant-Id` / `X-User-Id` never reach them, on any path, public ones included;
- on protected paths they get exactly one `X-Tenant-Id` and one `X-User-Id`, both from the
  verified token, and the caller in `scope["state"]["principal"]`;
- a request with several `X-Tenant-Id` headers is refused unless every copy matches the token;
- if the tenant registry is down, the request is refused with `503 tenancy_unavailable`
  (fail closed) and never reaches them;
- every response it writes carries an `X-Request-Id` (a ULID when the request had none).

`tenant_key()` accepts any non-blank tenant id (the format is Feature 15's decision) and
percent-encodes each part, so `tenant_key("a:b", "x")` and `tenant_key("a", "b:x")` can never
collide.

A service may be stricter than the guard (for example, Requests may also refuse `admin`
outside its own tenant); it may never be looser.

## Referencing the contract from a service spec

Put the service spec in `docs/api/` and reference the shared components with a relative `$ref`:

```yaml
paths:
  /v1/api/requests/{id}:
    get:
      security: [{ bearerAuth: [] }]
      parameters:
        - $ref: './common/tenant-guard.yaml#/components/parameters/TrustedTenantId'
        - $ref: './common/tenant-guard.yaml#/components/parameters/RequestId'
      responses:
        '401': { $ref: './common/tenant-guard.yaml#/components/responses/Unauthorized' }
        '403': { $ref: './common/tenant-guard.yaml#/components/responses/TenantMismatch' }
        '404': { $ref: './common/tenant-guard.yaml#/components/responses/NotFoundOrOtherTenant' }
        '503': { $ref: './common/tenant-guard.yaml#/components/responses/TenancyUnavailable' }
```

## Using it in the gateway (Fastify)

```ts
import { registerTenantGuard } from '@dwms/tenant-guard';
registerTenantGuard(app, (token) => tokenService.verifyAccessToken(token));
```

## Running the tests

```bash
# Python, from the repository root
python -m pip install "./shared/tenancy/python[test]"
python -m pytest shared/tenancy/python/tests      # guard unit tests (G3–G7)
python -m pytest tests/tenant-isolation -v        # isolation suite (T1–T11)

# TypeScript gateway guard (this package uses pnpm, like the rest of the repository)
cd shared/tenancy/ts
pnpm install --frozen-lockfile
pnpm test
pnpm run typecheck
```

CI runs all of the above on every pull request that touches the guard, the contract or the
suite (`.github/workflows/tenant-isolation.yml`).

## Test evidence

Service-guard suite run on Windows (Python 3.12.10, pytest 9.2.0), first version: 34 passed.
The current numbers are in the CI run of the pull request.

![pytest run: 34 passed](docs/evidence/pytest-windows.png)
