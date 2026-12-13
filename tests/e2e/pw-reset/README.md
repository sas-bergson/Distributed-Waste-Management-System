# 13/TEST: password reset — end-to-end, contract and failure-path tests

Tests for Feature 13 (password reset, Objective 3), written against the contract
in `docs/api/gateway-password-reset.yaml`, not against the implementation. They
call a **running gateway over HTTP**, exactly as a client would, and never import
gateway source code.

| File | What it checks |
|---|---|
| `01-request.e2e.test.ts` | `POST …/password-reset/request`: documented `200` message; identical answer for unknown emails (no account enumeration); one unused token stored as a 64-char SHA-256 digest; 15-minute expiry; case-insensitive email; a new request invalidates the previous token; 10 rejected bodies (`400`); a rejected body creates no token |
| `02-confirm.e2e.test.ts` | `POST …/password-reset/confirm`: `204` with no body, new **Argon2id** hash, token consumed; `401 INVALID_RESET_TOKEN` for replayed, expired, already-used, never-issued tokens and for the stored digest itself; 11 rejected bodies (`400`) that must **not** consume the token; one citizen's token cannot touch another account; two simultaneous confirms → exactly one `204` and one `401` |
| `03-contract.e2e.test.ts` | Pins the contract the suite relies on (documented status codes, shared error envelope, `additionalProperties: false`). If the spec changes, this file fails first and says what changed |
| `04-cross-feature.e2e.test.ts` | Features 11 → 13 → 12 together: a registered citizen can log in; after a reset the **new** password logs in and the **old** one does not; refresh tokens issued before the reset are revoked (ADR-0001) |
| `test/offline/helpers.test.ts` | The suite's own helpers: the contract checker must reject undocumented statuses, wrong bodies, bodies on `204`, wrong content types |

Every HTTP response in files 01–02 is also checked against the OpenAPI schema
(`contract.ts`): a status code the spec does not document fails the test.

## How this meets the TEST definition of done

| Requirement (Lecture 1, role contracts) | Where |
|---|---|
| Failing test first | The whole e2e suite fails until Feature 13 IMP is merged and running |
| Happy path, full endpoint | `01` first test, `02` first test |
| ≥ 5 edge cases (empty, invalid, unauthorized, stale, tenant-mismatch) | empty and invalid bodies (`01`, `02`, fixtures); unauthorized = never-issued and digest-as-token (`02`); stale = expired, used, superseded (`01`, `02`); tenant-mismatch: see note below |
| Contract test against the OpenAPI schema | `contract.ts` on every response, `03`, and `pnpm spec:lint` (Spectral) |
| Failure-path test (system must NOT succeed) | rejected request creates no token (`01`); refused confirms leave the password unchanged (`02`); rejected bodies do not consume the token (`02`) |
| Fixtures in `tests/fixtures/<feature>/` | `tests/fixtures/pw-reset/` |

**Tenant-mismatch.** Both endpoints are unauthenticated and the Feature 11 `citizens`
table has no tenant, so there is no tenant to mismatch. The equivalent isolation
risk for this feature — one account's token changing another account's password —
is tested in `02` ("one citizen's token never changes another citizen's password").

## Run it

Prerequisites: the gateway with Features 11 and 13, its database migrated, both
reachable from this machine.

```bash
cd tests/e2e/pw-reset
pnpm install
pnpm test            # offline helper checks (what CI runs)
pnpm test:e2e        # the real suite, needs the running gateway + database
pnpm spec:lint       # Spectral lint of the Feature 13 spec
```

`04-cross-feature` also needs Feature 12 (login/refresh). Until Features 11, 12
and 13 share one account store, that file is expected to fail — see "Findings".

## Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `GATEWAY_URL` | `http://localhost:8080` | Gateway under test (port published by Compose) |
| `PW_RESET_DATABASE_URL` | `$AUTH_DATABASE_URL`, else the `.env.example` DSN | Database holding `citizens` and `password_reset_tokens` |
| `RESET_REQUEST_PATH` / `RESET_CONFIRM_PATH` | `/api/v1/auth/password-reset/request` / `…/confirm` | As in the spec |
| `REGISTER_PATH` | `/api/v1/auth/register` | Feature 11 |
| `AUTH_PREFIX` | `/auth` | Feature 12 login/refresh prefix (same default as `tests/e2e/auth-jwt`) |
| `SPEC_PATH` | `docs/api/gateway-password-reset.yaml` | Contract to validate against |
| `CITIZEN_TABLE` / `RESET_TOKEN_TABLE` | `citizens` / `password_reset_tokens` | Table names of the Feature 11/13 migrations |

## Why the suite touches the database

The raw reset token is, by design, never returned over HTTP: it is meant to reach
the citizen by email. A black-box test therefore cannot read it. The suite stores
a token it generated itself, hashed with SHA-256 exactly as the spec says the
gateway stores it, and then calls the API with the raw value. This also proves the
gateway compares tokens by SHA-256 digest. The suite reads the database only to
check what the spec promises about storage (digest only, 15-minute expiry, token
consumed, Argon2id hash). All test accounts use the reserved `example.test` domain
and a per-run id, so runs never collide and no real data is touched.

## Findings for Feature 13 IMP (raised on the IMP PR)

1. **The token is never delivered.** `server.ts` builds `PasswordResetService` without a
   `dispatcher`, so a real citizen never receives the token and cannot complete a reset.
   Delivery belongs to Feature 38 (email + SMS); the spec should say how the token reaches
   the user.
2. **Reset and login use different account stores** (`citizens` + Argon2id vs `auth.users`
   + bcrypt in PR #98). A reset would not change the password login checks. Caught by `04`.
3. **Sessions survive a reset.** ADR-0001 requires a password change to revoke the
   refresh-token family; the reset does not. Caught by `04`.
4. **No rate limit documented.** The request endpoint sends emails and is unauthenticated;
   the spec documents no `429`. Lecture 3 lists `429` + `Retry-After` for this case.
5. **Error envelope lacks `request_id`.** Lecture 2's gateway envelope carries `request_id`;
   the spec's `ErrorEnvelope` does not.
6. **Spec server URL is `:8000`;** the gateway listens on `:8080` (Compose, `.env.example`).
