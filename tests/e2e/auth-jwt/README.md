# 12/TEST: JWT login & refresh — end-to-end and security tests

Black-box tests for Feature 12 (JWT login & refresh, ADR-0001). They talk to a **running gateway over HTTP only**, the way a mobile app, a browser or an attacker would. They never import the gateway's source code.

| File | What it checks |
|---|---|
| `01-login.e2e.test.ts` | `/healthz`, the JWKS (no private key fields, RSA ≥ 2048 bits), login → RS256 access token with every ADR-0001 claim (`iss`, `aud`, `sub`, `role`, `tenant_id`, `iat`, `exp`, `jti`), 15-minute lifetime, opaque 256-bit refresh token, no user enumeration, and register → login (Features 11 + 12) |
| `02-refresh.e2e.test.ts` | Refresh rotation, single use, reuse detection that revokes the whole family, other sessions unaffected, concurrent refresh, logout, fake or missing refresh tokens |
| `03-security.e2e.test.ts` | Forged tokens (`alg: none`, tampered payload, HS256 key confusion, attacker RSA key, wrong scheme) against a protected route; timing-based user enumeration; brute-force rate limiting |

## Run it

1. Start the gateway under test (with its database migrated and the test user seeded).
2. In this folder:

```bash
pnpm install
pnpm test
```

Wait about a minute between full runs: the gateway's rate limiter counts every request the suite makes.

## Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `GATEWAY_URL` | `http://localhost:8080` | Where the gateway is listening |
| `AUTH_PREFIX` | `/auth` | Prefix of login/refresh/logout (ADR-0001 names `/api/v1/auth`) |
| `REGISTER_PATH` | `/api/v1/auth/register` | Citizen registration (Feature 11) |
| `PROTECTED_PATH` | *(empty)* | A route that requires a valid access token. While empty, the forgery tests are **skipped** |
| `E2E_EMAIL` / `E2E_PASSWORD` | `e2e.citizen@example.test` / `E2e-Test-Password-123` | A local test account seeded into the dev database. Never a real person |

## Test account

The suite logs in as a local test user, which must exist in `auth.users` with role `citizen`. For the PR #98 gateway (bcrypt), from `services/gateway` of the code under test (PowerShell):

```powershell
$hash = node -e "console.log(require('bcryptjs').hashSync('E2e-Test-Password-123', 10))"
"INSERT INTO auth.users (email, password_hash, role, tenant_id) VALUES ('e2e.citizen@example.test', '$hash', 'citizen', 'district-douala-01') ON CONFLICT (email) DO NOTHING;" | docker exec -i dwms-auth-db psql -U dwms_auth_user -d dwms_auth
```
