# Citizen Registration (Feature 11)

| Field       | Value                             |
| ----------- | --------------------------------- |
| **Service** | Gateway                           |
| **Feature** | Feature 11 — Citizen Registration |
| **Owner**   | IMP — lesliecheghe                |
| **Status**  | Draft                             |

## 1. Purpose

The Citizen Registration feature allows a new citizen to create an account through the DWMS Gateway.

The Gateway accepts the citizen's full name, email address, and password, validates the request, hashes the password, and stores the citizen's account in the PostgreSQL database configured for the project.

After successful registration:

- The citizen receives a unique account ID.
- The email address is stored in normalized form.
- The password is stored as an Argon2id hash, never as plaintext.
- The account becomes active immediately.
- Email verification is not required.
- No access or refresh tokens are issued during registration. Authentication is handled separately through the login flow.

The registration endpoint is:

`POST /api/v1/auth/register`

## 2. Where It Fits

The registration functionality is implemented inside the Gateway service.

The Gateway handles HTTP requests and delegates registration logic to the registration service. The registration service uses a repository to interact with PostgreSQL through the Gateway's database connection.

```mermaid
flowchart TD
    A[Citizen / Client] -->|POST /api/v1/auth/register| B[Gateway]
    B --> C[Registration Controller]
    C --> D[Registration Service]
    D --> E[Password Hasher]
    D --> F[Citizen Repository]
    F --> G[(Project PostgreSQL Database)]
```

### Request flow

1. The client submits the citizen's registration details.
2. The Gateway validates the request against the registration schema.
3. The registration controller passes the validated details to the registration service.
4. The registration service normalizes the email and checks whether it already exists.
5. The password hasher generates an Argon2id hash.
6. The citizen repository inserts the new citizen into PostgreSQL.
7. The Gateway returns the citizen's ID, full name, and email address.

## 3. API

### 3.1 OpenAPI specification

The registration endpoint is documented in the project's OpenAPI specification.

<swagger-ui src="../../api/openapi.yaml"/>

### 3.2 Registration endpoint

| Property       | Value                   |
| -------------- | ----------------------- |
| Method         | `POST`                  |
| Endpoint       | `/api/v1/auth/register` |
| Content-Type   | `application/json`      |
| Success status | `201 Created`           |

### 3.3 Request body

The request must contain exactly these three properties:

| Field       | Type   | Constraints                                |
| ----------- | ------ | ------------------------------------------ |
| `full_name` | String | Minimum 2, maximum 120 characters          |
| `email`     | String | Valid email format, maximum 254 characters |
| `password`  | String | Minimum 8, maximum 128 characters          |

All three fields are required. Additional properties are rejected.

Example:

```json
{
  "full_name": "John Doe",
  "email": "john@example.com",
  "password": "StrongPassword123"
}
```

### 3.4 Successful response

A successful registration returns HTTP `201 Created`.

```json
{
  "message": "Citizen registered successfully",
  "citizen": {
    "id": "00000000-0000-4000-8000-000000000001",
    "full_name": "John Doe",
    "email": "john@example.com"
  }
}
```

The response does not expose the password or password hash.

### 3.5 Registration behaviour

The implementation applies the following rules:

- **Email normalization:** Leading and trailing whitespace is removed, and the email is converted to lowercase before storage.
- **Email uniqueness:** Email uniqueness is case-insensitive.
- **Name normalization:** Leading and trailing whitespace is removed from the full name.
- **Password hashing:** Passwords are hashed before they are stored.
- **Account activation:** The account is active immediately after successful registration; no email verification is required.
- **Duplicate registration:** An email address that already exists cannot be registered again.
- **Unexpected fields:** Additional request properties are rejected rather than silently removed.

### 3.6 Gateway health endpoint

The Gateway also exposes a health endpoint:

| Property       | Value     |
| -------------- | --------- |
| Method         | `GET`     |
| Endpoint       | `/health` |
| Success status | `200 OK`  |

Successful response:

```json
{
  "status": "ok"
}
```

This is an implementation health endpoint and is separate from the registration operation documented in the OpenAPI specification.

## 4. Data Model

### 4.1 Citizens table

The registration feature stores citizen records in the `citizens` table.

| Column          | PostgreSQL type | Constraints / Default                            |
| --------------- | --------------- | ------------------------------------------------ |
| `id`            | UUID            | Primary key; generated using `gen_random_uuid()` |
| `full_name`     | VARCHAR(120)    | NOT NULL                                         |
| `email`         | VARCHAR(254)    | NOT NULL                                         |
| `password_hash` | TEXT            | NOT NULL                                         |
| `created_at`    | TIMESTAMPTZ     | NOT NULL; defaults to `CURRENT_TIMESTAMP`        |

### 4.2 Email uniqueness

A unique index is created on the lowercase form of the email address:

`citizens_email_lower_unique`

The index uses:

`lower(email)`

This prevents duplicate email addresses that differ only in letter casing.

The repository also checks for an existing email before attempting insertion. The database unique index provides an additional guarantee when concurrent registration requests attempt to use the same email.

### 4.3 Database migration

The table and its unique index are created by:

`services/gateway/migrations/1795990268557_create-citizens-table.js`

The migration is executed using `node-pg-migrate`.

The migration creates the table and index in the PostgreSQL database to which the Gateway is configured to connect.

The migration does not create or provision a PostgreSQL server, database, or database user. Those are responsibilities of the project's database and infrastructure setup.

### 4.4 Database ownership and connection

The Gateway uses the PostgreSQL connection configuration already provided by the project.

The connection settings are defined in the repository's root environment configuration and include:

- `POSTGRES_HOST`
- `POSTGRES_PORT`
- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`

The Gateway uses these existing settings to establish its PostgreSQL connection pool. It does not require a separate `AUTH_DATABASE_URL` variable.

The citizen records are owned by the Gateway service. Other services should not access the Gateway's tables directly; cross-service communication should use the project's agreed service interfaces.

Using the project's existing PostgreSQL configuration does not, by itself, establish a separate logical database or schema for the Gateway. The actual database and schema arrangement follows the project's database architecture and infrastructure configuration.

## 5. Configuration

The Gateway uses the existing PostgreSQL configuration provided in the repository's root environment file.

| Variable            | Required | Default                      | Meaning                                                     |
| ------------------- | -------- | ---------------------------- | ----------------------------------------------------------- |
| `POSTGRES_HOST`     | Yes      | As configured by the project | PostgreSQL server hostname                                  |
| `POSTGRES_PORT`     | Yes      | As configured by the project | PostgreSQL server port                                      |
| `POSTGRES_DB`       | Yes      | As configured by the project | PostgreSQL database name                                    |
| `POSTGRES_USER`     | Yes      | As configured by the project | PostgreSQL username                                         |
| `POSTGRES_PASSWORD` | Yes      | As configured by the project | PostgreSQL password                                         |
| `NODE_ENV`          | No       | `development`                | Runtime environment: `development`, `test`, or `production` |
| `HOST`              | No       | `0.0.0.0`                    | Gateway server bind address                                 |
| `PORT`              | No       | `3000`                       | Gateway HTTP server port; must be between 1 and 65535       |

### 5.1 Environment file

The repository provides a root `.env.example` file containing the project's environment configuration template.

For local development:

1. Copy the root `.env.example` to `.env`.
2. Supply the appropriate local values for the existing PostgreSQL settings.
3. Ensure the configured PostgreSQL server and database are available.
4. Do not commit `.env` or actual credentials.

Do not introduce a separate database connection variable for Feature 11. The Gateway must use the PostgreSQL configuration already established by the project.

Production credentials must be supplied through the project's approved deployment secret-management mechanism. Actual credentials must never be committed to the repository.

## 6. Error Handling

The registration endpoint can return the following errors.

| HTTP status | Error code              | Meaning                                                      |
| ----------- | ----------------------- | ------------------------------------------------------------ |
| `400`       | `VALIDATION_ERROR`      | The request contains missing, invalid, or unexpected fields. |
| `409`       | `EMAIL_ALREADY_EXISTS`  | An account with the supplied email address already exists.   |
| `500`       | `INTERNAL_SERVER_ERROR` | An unexpected server error occurred.                         |

### 6.1 Validation error

Example:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request contains invalid or missing fields."
  }
}
```

This can occur when:

- A required field is missing.
- The email address is invalid.
- The password does not meet the length requirements.
- The full name does not meet the length requirements.
- An unexpected property is included in the request.

### 6.2 Duplicate email error

Example:

```json
{
  "error": {
    "code": "EMAIL_ALREADY_EXISTS",
    "message": "An account with this email already exists."
  }
}
```

This is returned when the email address is already registered. The check is case-insensitive.

### 6.3 Internal server error

Example:

```json
{
  "error": {
    "code": "INTERNAL_SERVER_ERROR",
    "message": "An unexpected error occurred."
  }
}
```

Unexpected errors are logged by the Gateway, while the client receives a generic error response.

## 7. Password Security

The implementation uses Argon2id to hash citizen passwords.

The configured parameters are:

| Parameter   |              Value |
| ----------- | -----------------: |
| Algorithm   |           Argon2id |
| Memory cost | 65536 KiB (64 MiB) |
| Time cost   |                  3 |
| Parallelism |                  4 |

The password hash is stored in the `password_hash` column.

The original password is never stored in the database or returned in the registration response.

Password verification is performed using the Argon2 verification function.

## 8. Run and Test Locally

### 8.1 Prerequisites

Before running the Gateway, ensure that the following are available:

- Node.js compatible with the repository's requirements.
- pnpm.
- PostgreSQL.
- The PostgreSQL server and database configured through the project's existing environment settings.

The configured database must be available before the migration can be executed.

### 8.2 Install dependencies

From the repository root:

```bash
pnpm --dir services/gateway install
```

### 8.3 Configure the environment

Create the root `.env` file from `.env.example`.

Ensure that the existing PostgreSQL settings are populated with the appropriate local values:

- `POSTGRES_HOST`
- `POSTGRES_PORT`
- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`

Do not add or configure a separate `AUTH_DATABASE_URL` variable.

Ensure the PostgreSQL server is running and the configured database is accessible.

### 8.4 Run database migrations

From the repository root:

```bash
pnpm --dir services/gateway db:migrate
```

This runs the Gateway's pending migrations against the PostgreSQL database configured for the project.

### 8.5 Start the Gateway

Run the development server:

```bash
pnpm --dir services/gateway dev
```

The Gateway defaults to port `3000`, unless overridden by the `PORT` environment variable.

### 8.6 Run tests

Execute the Gateway test suite:

```bash
pnpm --dir services/gateway test
```

The Feature 11 implementation contains 14 tests across three test files:

| Test file                                    | Number of tests | Coverage                                                                          |
| -------------------------------------------- | --------------: | --------------------------------------------------------------------------------- |
| `test/routes/registration.routes.test.ts`    |               6 | Health endpoint and registration HTTP behaviour                                   |
| `test/services/registration.service.test.ts` |               5 | Registration logic, email normalization, duplicate handling, and failure handling |
| `test/utils/password-hasher.test.ts`         |               3 | Password hashing and verification                                                 |

The route and service tests use mocked dependencies. They do not verify actual PostgreSQL persistence. The password-hasher tests exercise the Argon2 implementation.

### 8.7 Type-check the Gateway

Run:

```bash
pnpm --dir services/gateway typecheck
```

This checks the Gateway TypeScript code without emitting compiled files.

## 9. Limits and Known Gaps

The following capabilities are not implemented by Feature 11:

- Email verification.
- Login and token issuance.
- Access-token and refresh-token management.
- Password reset.
- Account recovery.
- PostgreSQL server, database, and user provisioning.

Registration creates an active citizen account. Authentication and token management are separate responsibilities.

The existing route and service tests use mocked dependencies, so they do not establish that the complete registration flow has been tested against a live PostgreSQL database.

## 10. Related References

| Resource                          | Location                                                                        |
| --------------------------------- | ------------------------------------------------------------------------------- |
| OpenAPI specification             | `docs/api/openapi.yaml`                                                         |
| Gateway implementation            | `services/gateway/`                                                             |
| Registration routes               | `services/gateway/src/modules/auth/routes/registration.routes.ts`               |
| Registration controller           | `services/gateway/src/modules/auth/controllers/registration.controller.ts`      |
| Registration service              | `services/gateway/src/modules/auth/services/registration.service.ts`            |
| Registration schema               | `services/gateway/src/modules/auth/schemas/registration.schema.ts`              |
| Citizen repository                | `services/gateway/src/modules/auth/repositories/postgres-citizen.repository.ts` |
| Password hasher                   | `services/gateway/src/modules/auth/utils/password-hasher.ts`                    |
| Database migration                | `services/gateway/migrations/1795990268557_create-citizens-table.js`            |
| Gateway environment configuration | `services/gateway/src/config/env.ts`                                            |
| Gateway database configuration    | `services/gateway/src/config/database.ts`                                       |

**Architecture Decision Record:** No Feature 11-specific ADR is referenced by this implementation document.
