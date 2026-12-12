# Shared tenant guard (Feature 17)

Implements the contract in [`docs/api/common/tenant-guard.yaml`](../../docs/api/common/tenant-guard.yaml):
one district must never see or change another district's data, and a client can never
choose its own tenant.

| Part | Where | Rules |
|---|---|---|
| Gateway: strip client `X-Tenant-Id` / `X-User-Id`, set them from the verified token | `ts/src/tenant-headers.ts` | G1, G2 |
| Services: re-verify the token, reject a mismatching header, refuse suspended tenants, scope queries and keys by tenant | `python/dwms_tenancy/` | G3–G7 |
| Lab: mocks of Feature 12 (RS256 issuer + JWKS) and Feature 15 (tenant registry) | `../../tests/tenant-isolation/lab/` | — |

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

## Using it in the gateway (Fastify)

```ts
import { registerTenantGuard } from '@dwms/tenant-guard';
registerTenantGuard(app, (token) => tokenService.verifyAccessToken(token));
```

## Running the tests

```bash
# Python (from the repository root)
pip install "PyJWT[crypto]" pytest
python -m pytest shared/tenancy/python/tests

# TypeScript
cd shared/tenancy/ts && npm install && npm test && npm run typecheck
```

## Test evidence

Service-guard suite run on Windows (Python 3.12.10, pytest 9.2.0): 34 passed.

![pytest run: 34 passed](docs/evidence/pytest-windows.png)
