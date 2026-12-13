# Citizen Authentication & RS256 JWT Reference

This technical reference documents **Feature 12** (`services/gateway`), implementing stateless RS256 JSON Web Token issuance, single-use refresh token rotation, and public JWKS key discovery in compliance with **ADR-0001**.

!!! info "Service & Port Standardization"
    The Gateway service listens on port **`8080`** across local Docker Compose and Kubernetes deployments. All downstream microservices verify tokens offline using `GET /.well-known/jwks.json`.

---

## Authentication & Token Rotation Flow

```mermaid
sequenceDiagram
    autonumber
    participant Client as Citizen App / Web
    participant Gateway as Gateway (:8080)
    participant Service as Downstream Service

    Client->>Gateway: POST /api/v1/auth/login (email, password)
    Gateway-->>Client: 200 OK { accessToken (RS256, 15m), refreshToken (7d) }

    Client->>Service: API Request + Authorization: Bearer <accessToken>
    Service->>Gateway: GET /.well-known/jwks.json (cached public key)
    Gateway-->>Service: 200 OK { keys: [ { kid, kty: "RSA", alg: "RS256" } ] }
    Service-->>Client: 200 OK (validated claims: iss, aud, sub, jti)

    Client->>Gateway: POST /api/v1/auth/refresh { refreshToken }
    Gateway-->>Client: 200 OK { newAccessToken, newRefreshToken }
```

---

## JWT Claims Specification (ADR-0001)

| Claim | Type | Value / Format | Purpose |
| :--- | :--- | :--- | :--- |
| `iss` | `string` | `dwms-auth-service` | Identifies the Gateway as the sole token issuer. |
| `aud` | `string` | `dwms-microservices` | Restricts token acceptance to internal DWMS services. |
| `sub` | `string` | UUID v4 | Unique citizen or agent user identifier. |
| `role` | `string` | `citizen` \| `agent` \| `admin` | Role-based access control claim enforced at route level. |
| `jti` | `string` | UUID v4 | Unique token identifier for replay protection and audit logs. |
| `iat` | `number` | Unix timestamp | Token issuance time. |
| `exp` | `number` | `iat + 900` | 15-minute access token expiration window. |

---

## Endpoints Summary

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/login` | Public | Validates credentials and returns an RS256 access/refresh pair. |
| `POST` | `/api/v1/auth/refresh` | Refresh Token | Invalidates the presented refresh token and issues a rotated pair. |
| `POST` | `/api/v1/auth/logout` | Refresh Token | Revokes the active refresh token family immediately. |
| `GET` | `/.well-known/jwks.json` | Public | Publishes the active RSA public key set for zero-latency verification. |

!!! warning "Refresh Token Replay Protection"
    Refresh tokens are single-use. Presenting an already-rotated refresh token immediately rejects the request with `401 Unauthorized` to prevent session hijacking.

---

## Quick Verification (`curl`)

### Login

```bash
curl -s -X POST http://localhost:8080/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"citizen@dwms.local","password":"StrongPass123!"}'
```

### Fetch JWKS

```bash
curl -s http://localhost:8080/.well-known/jwks.json | jq .
```

### Refresh Session

```bash
curl -s -X POST http://localhost:8080/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refreshToken":"<REFRESH_TOKEN>"}'
```

---

## Interactive OpenAPI Specification

<swagger-ui src="../../api/gateway-jwt-auth.yaml"/>
