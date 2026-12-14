# Feature 12: JWT login and refresh, end-to-end test plan

| | |
|---|---|
| **Feature** | 12, JWT login and refresh (Objective 3, Group 2 – Authentication) |
| **Role** | TEST (`12/TEST`) |
| **Author** | `Tantoh Perez Wirna Junior` · Matricule `ICTU20241310` · GitHub `junior25hacker` |
| **Service under test** | `gateway` (`services/gateway`, port `8080`) |
| **Suite** | `tests/e2e/auth-jwt/` (Vitest + `jose`, 32 tests, black box over HTTP) |
| **Pull request** | [#176 – test/obj3/tantohperez/jwt-e2e](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/176) → `test/obj3/jwt-e2e` |
| **Status** | Draft for team review · failing-first · last run **13 Dec 2026** |

!!! abstract "Purpose of this page"
    This is the **initial test plan** for Feature 12, written for the team to review before the
    work goes further. It states:

    - what the TEST role checks, and why;
    - which documents and code each check is based on;
    - the result of a first live run against the implementer's code in Docker;
    - the open questions the implementer, the DOC role and the services that consume tokens need to settle.

---

## 1. What Feature 12 does

Feature 12 is the **badge office** of DWMS. A citizen logs in once at the gateway and receives
two tokens:

- an **access token**: a JWT signed with **RS256** that lives for **15 minutes**;
- a **refresh token**: an opaque, single-use token for getting a new pair.

Every other service (`locations`, `requests`, `realtime`, …) checks the access token **on its own**.
It uses the gateway's public key from `GET /.well-known/jwks.json` and makes no call back to the gateway.
From the token it reads who the caller is (`sub`), what they may do (`role`) and which district's
data they may see (`tenant_id`). This is the Zero-Trust design in ADR-0001.

```mermaid
flowchart LR
    C["Citizen app / Dashboard"] -- "1. POST login" --> G["Gateway :8080<br/>Feature 12"]
    G -- "2. access + refresh token" --> C
    C -- "3. Bearer access token" --> S["locations · requests · realtime<br/>(token consumers)"]
    S -. "4. GET /.well-known/jwks.json<br/>(cached 1 h)" .-> G
    G --- DB[("PostgreSQL<br/>auth.users · auth.refresh_tokens")]
    T["12/TEST suite"] == "black-box HTTP" ==> G
    T == "verifies tokens like a consumer" ==> S
```

!!! info "Why this feature matters for the rest of the system"
    If Feature 12 issues a wrong token (wrong algorithm, issuer, audience or claim), **every**
    service that depends on it rejects the user or, worse, accepts a forged token. This suite
    therefore tests the gateway **from the outside**, exactly as a consumer service and an
    attacker would see it.

---

## 2. Sources this plan is based on

The suite was written from the **contract**, not from the code, so the code can be shown to fail.

| Source | Owner | What it gives the tests | Status (13 Dec) |
|---|---|---|---|
| ADR-0001, JWT authentication ([PR #17](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/17)) | Group 2 | RS256 only, JWKS + `kid`, 15-minute access token, claims `iss`, `aud`, `sub`, `role`, `tenant_id`, `iat`, `exp`, `jti`, single-use refresh rotation with family reuse detection | Merged before the 1 Dec reset; not in today's `main` |
| Feature 12 technical reference + OpenAPI ([PR #284](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/284), `12/DOC`) | Rostant87 | Endpoint list, claim table, `iss = dwms-auth-service`, `aud = dwms-microservices`, 15-minute expiry, logout `204` | Open, targets `feat/obj3/jwt-flow` |
| Implementation ([PR #98](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/98), commit `a1ee26a`) | Rostant87 | The only Feature 12 code written so far; used for the live run | **Closed 13 Dec.** 12/IMP is being reassigned; no replacement PR yet |
| Registration, Feature 11 ([PR #165](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/165)) | lesliecheghe | `POST /api/v1/auth/register`, used by the "register then log in" test | Open |

!!! warning "No implementer plan for Feature 12 yet"
    PR #98 contained code and unit tests but **no technical page** under `docs/`. The
    `docs/templates/imp-technical-doc.md` page that the course requires was never written for it.
    The closest written plan is the `12/DOC` reference in PR #284. This test plan uses **ADR-0001
    as the source of truth** and lists every point where #284 or the code disagrees with it
    (section 6), so the new 12/IMP owner has one list to settle.

---

## 3. What is tested

The suite has **32 tests in three files**. Each test is one sentence that a non-programmer can read.

### 3.1 Login and token shape (`01-login.e2e.test.ts`, 15 tests)

| ID | Test | Expected result | Based on |
|---|---|---|---|
| L-01 | `GET /healthz` answers | `200` | Compose healthcheck |
| L-02 | JWKS lists RS256 signing keys, each with a `kid` | `kty: RSA`, `alg: RS256`, `kid` present | ADR-0001 |
| L-03 | JWKS never leaks private key material | No `d`, `p`, `q`, `dp`, `dq`, `qi` | Security |
| L-04 | RSA keys are at least 2048 bits | Modulus ≥ 2048 bits | Security |
| L-05 | Login answers with a Bearer token pair lasting 15 minutes | `token_type: Bearer`, `expires_in: 900` | ADR-0001, #284 |
| L-06 | Access token is RS256 and verifies against the JWKS | Signature valid, `iss`/`aud` match | ADR-0001 |
| L-07 | Token carries every required claim | `iss`, `aud`, `sub`, `role`, `tenant_id`, `iat`, `exp`, `jti` | ADR-0001 |
| L-08 | Token expires exactly 15 minutes after it was issued | `exp − iat = 900`, `iat` ≈ now | ADR-0001 |
| L-09 | Every login gets a new, unique `jti` | Two logins → two `jti` | ADR-0001 (replay audit) |
| L-10 | Refresh token is opaque with ≥ 256 bits of randomness | Not a JWT; decodes to ≥ 32 bytes | ADR-0001 |
| L-11 | Wrong password | `401`, no tokens | Security |
| L-12 | Unknown email gives the same answer as a wrong password | Same status and body | No user enumeration |
| L-13 | Missing password | `400`, not a crash | Input validation |
| L-14 | Email matching ignores capital letters | Upper-case email still logs in (`200`) | Usability |
| L-15 | A citizen who registers (Feature 11) can then log in | Register `201` → login `200` | Features 11 + 12 |

### 3.2 Refresh, reuse detection and logout (`02-refresh.e2e.test.ts`, 8 tests)

| ID | Test | Expected result | Based on |
|---|---|---|---|
| R-01 | A valid refresh token gives a brand-new pair for the same user | `200`, new tokens, same `sub` | ADR-0001 |
| R-02 | A refresh token works only once | Second use → `401` | ADR-0001 rotation |
| R-03 | After a replay, even the newest token of that session dies | Whole family revoked | ADR-0001 reuse detection |
| R-04 | A replay in one session does not log out the user's other sessions | Other family still works | ADR-0001 (`family_id`) |
| R-05 | Two refreshes at the same moment cannot create two sessions | At most one `200` | Race condition |
| R-06 | After logout the refresh token is dead | Logout `200`/`204`, then `401` | ADR-0001, #284 |
| R-07 | A made-up refresh token | `401` | Security |
| R-08 | No refresh token in the request | `400` | Input validation |

### 3.3 Attacks a hacker would try (`03-security.e2e.test.ts`, 9 tests)

| ID | Attack or check | Expected result | Why it matters |
|---|---|---|---|
| S-01 | Control: a genuine token on a protected route | `200` | Proves the route works |
| S-02 | No token at all | `401` | Basic access control |
| S-03 | `alg: none`, a token with no signature | `401` | Classic JWT bypass |
| S-04 | Change `role` to `admin`, keep the old signature | `401` | Privilege escalation |
| S-05 | HS256 "key confusion", signed with the **public** key | `401` | Algorithm confusion |
| S-06 | Signed with the attacker's own RSA key, reusing the real `kid` | `401` | Key substitution |
| S-07 | Genuine token sent with the `Basic` scheme | `401` | Scheme confusion |
| S-08 | Unknown email is not answered noticeably faster than a wrong password | Median time for unknown email ≥ 50 % of wrong-password time | Timing side channel (enumeration) |
| S-09 | 20 wrong passwords in a row for one email | At least one `429` | Brute force protection |

!!! note "S-01 to S-07 need a protected route"
    These tests are **skipped, not failed** while `E2E_PROTECTED_PATH` is empty: the gateway has no
    route behind the token check yet. Once one exists (for example `GET /api/v1/me` from the
    profile feature), set the variable and they run without any code change.

---

## 4. How the tests are run

**Before you start:** Docker Desktop, Node.js 20+, pnpm, and a gateway build with its migrations
applied. The suite never touches the database. It only needs **one test user**, using fictional data.

```powershell
# 1. Install the suite (once)
cd tests/e2e/auth-jwt
pnpm install

# 2. Point it at the running gateway and run it
$env:GATEWAY_URL = "http://localhost:8080"
pnpm test
```

| Variable | Default | Meaning |
|---|---|---|
| `GATEWAY_URL` | `http://localhost:8080` | Where the gateway listens |
| `AUTH_PREFIX` | `/auth` | Path of login, refresh and logout. Set it to `/api/v1/auth` for the #284 contract |
| `REGISTER_PATH` | `/api/v1/auth/register` | Feature 11 registration route |
| `PROTECTED_PATH` | *(empty)* | Any route that needs a token; empty skips S-01 to S-07 |
| `E2E_EMAIL` / `E2E_PASSWORD` | `e2e.citizen@example.test` / fictional | Local seeded test account, never a real person |

**Verify:** Vitest prints `Tests  N passed | N failed | N skipped (32)`.

!!! tip "Troubleshoot"
    - **Almost every test fails with `500`** after two runs in a row: the gateway's global limit of
      100 requests per minute was reached (see finding F-2). Wait 60 seconds and run again.
    - **`ECONNREFUSED`**: the gateway is not running, or not on `GATEWAY_URL`.
    - **All login tests fail with `401`**: the test user is not seeded in `auth.users`.

---

## 5. First live run (13 Dec 2026)

The code from PR #98 (`a1ee26a`) was built into a Docker image and started next to a throwaway
PostgreSQL 16 container. Throwaway RSA keys were mounted, the migrations were applied, and the suite
was run once against it. An earlier run on 11 Dec gave the same result.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"pie1": "#2E7D32", "pie2": "#C62828", "pie3": "#9E9E9E", "pieSectionTextColor": "#FFFFFF", "pieOuterStrokeWidth": "1px"}}}%%
pie showData
    title 12/TEST against PR #98 in Docker (32 tests)
    "Passed" : 22
    "Failed (real bugs)" : 3
    "Skipped (no protected route yet)" : 7
```

!!! success "What works (22 passed)"
    - Health check, JWKS with `kid`, RS256, ≥ 2048-bit key, no private fields.
    - Every ADR-0001 claim is present: `iss = dwms-auth-service`, `aud = dwms-microservices`,
      `role`, `tenant_id`, a unique `jti`, and exactly 900 seconds of lifetime.
    - Refresh rotation, single use, family revocation on replay, protection against the
      double-refresh race, logout (`204`).
    - The same error is returned for an unknown email and a wrong password.

!!! failure "What fails (3 real bugs for the implementer)"
    | Test | Observed | Cause |
    |---|---|---|
    | L-15 register → login | Login `401` | Registration writes the `citizens` table, but login reads `auth.users`. A new citizen can never log in |
    | S-08 timing leak | Unknown email **7 ms** vs wrong password **134 ms** | The password hash is skipped for unknown emails, so attackers can tell which emails have accounts |
    | S-09 brute force | 20 × `401`, never `429` | No per-account or per-IP login limit; only the global limit of 100 per minute |

### 5.1 Is the gateway ready for the services that need it?

| Check | Result | Evidence |
|---|---|---|
| Docker image builds as committed | ❌ **No** | `ERR_PNPM_LOCKFILE_CONFIG_MISMATCH`: the Dockerfile does not copy `pnpm-workspace.yaml` (finding F-1) |
| Container starts with Compose defaults | ❌ **No** | Crashes with `AUTH_DATABASE_URL is not configured`; the compose file in [PR #97](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/97) does not set it, and does not mount the RSA keys |
| Container starts with DB + keys + migrations | ✅ Yes | `Server listening at http://…:8080` |
| JWKS usable by consumers | ✅ Yes | `200`, `Cache-Control: public, max-age=3600` (ADR's 1 h cache) |
| Token accepted by consumer verifiers | ✅ Yes | Same `iss`, `aud` and RS256 settings as [#95](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/95) (locations), [#178](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/178) (requests), [#264](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264) (tenant guard) and [#210](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/210) (profile) |
| Health check reliable under load | ❌ **No** | Above 100 requests per minute `/healthz` answers `500`, not `429` (finding F-2) |
| Endpoints match the published reference (#284) | ❌ **No** | See section 6 |
| Merged into the module branch | ❌ **No** | `feat/obj3/jwt-flow` is still empty; PR #98 is closed |

!!! danger "Verdict on 13 Dec 2026"
    **Feature 12 is not ready for other services yet.** The token logic is sound and consumers
    can already verify its tokens. But the code is not merged, the image does not build as
    committed, Compose cannot start it, and the published reference describes different
    paths and field names than the code serves. The new 12/IMP owner can use this suite as the
    acceptance check: **32/32 passing (with a protected route set) means done.**

---

## 6. Contract differences to settle (for review)

These are the points where the sources disagree. The suite follows **ADR-0001** and makes paths
configurable, so it does not need rewriting whichever way the team decides.

| Topic | ADR-0001 | Reference #284 (12/DOC) | Code #98 (live) | Suite today |
|---|---|---|---|---|
| Login / refresh / logout path | `/api/v1/auth/*` | `/api/v1/auth/*` | `/auth/*` (`/api/v1/auth/login` → `404`) | `AUTH_PREFIX`, default `/auth` |
| JSON field names | n/a | `accessToken`, `refreshToken`, `expiresIn` | `access_token`, `refresh_token`, `expires_in` (camelCase body → `400`) | snake_case |
| `tenant_id` claim | Required | Not listed | Present | Required |
| Roles | `citizen`, `field_agent`, `supervisor`, `admin` | `citizen`, `agent`, `admin` | `citizen` (from DB) | ADR list |
| Refresh token for web clients | `HttpOnly` cookie on `/api/v1/auth/refresh` | JSON body | JSON body | JSON body |
| Access token lifetime | 15 min | 15 min | 15 min | 15 min (Compose #97 sets **60**) |
| `iss` / `aud` | `dwms-auth-service` / `dwms-microservices` | Same (aligned 13 Dec) | Same | Same |
| Logout success status | n/a | `204` | `204` | `200` or `204` |

---

## 7. Findings outside the test files

These were found while running the suite. They belong to the implementer, not to the TEST role,
so they are reported here and on the PR rather than fixed in someone else's code.

| ID | Finding | Suggested fix | Owner |
|---|---|---|---|
| F-1 | Docker build fails: `pnpm-workspace.yaml` not copied | Add it to both `COPY package.json pnpm-lock.yaml …` lines | 12/IMP |
| F-2 | Rate-limit errors become `500`, including on `/healthz` | Let the error handler keep `error.statusCode` for 4xx; exempt `/healthz` from the limit | 12/IMP |
| F-3 | `AUTH_DATABASE_URL`, key mount and migrations missing in Compose | Add them to the gateway service in #97 | Compose owner |
| F-4 | Two migration systems (raw `.sql` + node-pg-migrate `.js`) | Pick one | 12/IMP + 11/IMP |

---

## 8. Planned next steps

1. **Team review** of this plan, especially section 6 (12/IMP, 12/DOC, 11/IMP and the token consumers).
2. Change the suite's defaults to whatever is decided: `AUTH_PREFIX` and field names.
3. Add the reviewer's suggested spoofing test: a valid token plus an `X-Tenant-Id` header for another
   district must be ignored (tenant guard [#264](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264), case T4).
4. Enable S-01 to S-07 as soon as a protected route exists.
5. Re-run against the new 12/IMP pull request and publish the result here.

!!! question "Reviewers: please answer in PR #176"
    - Which path prefix is final: `/auth` or `/api/v1/auth`?
    - snake_case or camelCase token fields?
    - Is `tenant_id` a required claim (ADR) or not (#284)?
    - Which role names are final?

## Related

- ADR-0001, JWT authentication: [PR #17](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/17)
- Feature 12 reference and OpenAPI (12/DOC): [PR #284](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/284)
- Implementation under test (closed): [PR #98](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/98)
- This suite: [PR #176](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/176)
