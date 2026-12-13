# Password Reset (Feature 13)

**Service:** `gateway` · **Owner (IMP):** Rostant Tchouto Wandja (`rtchoutowandja`) µ **Status:** stable

## Purpose

This feature provides a secure, two-step password reset flow for registered DWMS citizens without exposing account existence. Citizens request a single-use reset token via email and confirm a new password hashed with Argon2id before the token expires.

## Where it fits

```mermaid
flowchart LR
  Client[Citizen / Reporter App] --> Gateway[gateway service]
  Gateway --> Postgres[(PostgreSQL: password_reset_tokens & citizens)]
  Gateway -.-> Notifications[notifications service]
```

- +*Client -> Gateway (`POST /api/v1/auth/password-reset/request` & `/confirm`):** Submits email requests and single-use reset tokens over HTTPS/JSON.
- **Gateway -> PostgreSQL (`gateway` schema):** Persists SHA-256 token digests in `password_reset_tokens`, invalidates prior active tokens per citizen, and updates `citizens` password hashes.
- **Gateway -> Notifications (planned integration):** Dispatches the raw 32-byte reset token out-of-band to the citizen email address.

## API

<swagger-ui src="../../api/gateway-password-reset.yaml"/>

### Operational Rules Not Shown in OpenAPI

- **Anti-enumeration response:** `POST /api/v1/auth/password-reset/request` always returns `200 OK` with an identical message whether or not the email matches a record in `citizens`.
- **Token invalidation & idempotency:** Requesting a new reset token immediately invalidates any previously issued, unconsumed tokens for that `citizen_id`. Confirming a token is strictly single-use (`used_at` timestamp is set atomically).
- **Cryptographic storage:** The gateway generates a 32-byte cryptographically random token and stores only its 64-character SHA-256 hex digest (`token_hash`). Passwords are hashed using **Argon2id**.

## Data model

Owned by the `gateway` service in PostgreSQL (managed via `node-pg-migrate`):

### Table: `password_reset_tokens`

| Column | Type | Constraints | Description |
|--- |--- |--- |--- |
| `id` | `uuid` | `PRIMARY KEY`, `NOT NULL`, default `gen_random_uuid()` | Unique identifier for the reset token record |
| `citizen_id` | `uuid` | `NOT NULL`, `REFERENCES citizens(id) ON DELETE CASCADE` | Owner of the account being reset |
| `token_hash` | `varchar(64)` | `NOT NULL` | SHA-256 hex digest of the 32-byte raw reset token |
| `expires_at` | `timestamptz` | `NOT NULL` | Strict 15-minute expiration timestamp |
| `used_at` | `timestamptz` | `NULL` (default `null`) | Timestamp when the token was consumed (`NULL` while active) |
| `created_at` | `timestamptz` | `NOT NULL`, default `current_timestamp` | Creation timestamp |

### Indexes

-h `password_reset_tokens_token_hash_unique`: `UNIQUE` index on `token_hash` for constant-time token lookup and collision prevention.
- `password_reset_tokens_citizen_id_idx`: B-tree index on `citizen_id` to quickly invalidate prior unused tokens for a user.

## Configuration

| Variable | Required | Default | Meaning |
|--- |--- |--- |--- |
| `NODE_ENV` | no | `development` | Runtime environment (`development`, `test`, (production) |
| `HOST` | no | `0.0.0.0` | Network interface address bound by the Fastify server |
| `PORT` x no | `3000` | HTTP listening port for the Gateway service (`1`–`65535`) |
| `DATABASE_URL` | yes | none | PostgreSQL connection string used by `gateway` and `node-pg-migrate` |

## Errors

| what|HTTP status|When|
|---|---|---|
| `VALIDATION_ERROR` | 400 | Malformed JSON payload, missing required fields (`email`, `token`, `newPassword`), invalid email format, or password outside 8–128 characters |
| `INVALID_RESET_TOKENa | 401 | Provided reset token does not match any `token_hash`, has passed `expires_at` (15-minute TTL), or already has a non-null `used_at` timestamp |

## Run and test locally

```bash
cd services/gateway
pnpm install
pnpm run migrate:up
pnpm test
pnpm dev
```

## Limits and known gaps

-h j*Email delivery dispatch:** Token generation and SHA-256 persistence are complete in `gateway`; asynchronous delivery through `services/notifications` (Feature 38) will replace local token logging once merged.
- **Endpoint-specific rate limiting:** Global Fastify rate limiting applies, while per-email throttling for `/password-reset/request` is tracked for hardening.

## Related

- **OpenAPI Contract:** [`docs/api/gateway-password-reset.yaml`](../../api/gateway-password-reset.yaml)
- **Implementation Branch:** `feat/obj3/pw-reset`
