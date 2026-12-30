# Tenant CRUD (Feature 15)

**Service:** `gateway` · **Owner (IMP):** Christian Tembeg (`@ChristianTembeg`) · **Status:** draft

## Purpose

Defines the Tenant CRUD contract and lifecycle operations for the Distributed Waste Management System (DWMS) under `/v1/api`.

## Where it fits

- **Clients -> Gateway (`/v1/api`):** Authenticated administrative clients manage tenant resources via `/v1/api/tenants` and `/v1/api/tenants/{tenantId}`.
- **Gateway -> Tenant Guard & Auth:** Enforces authentication, admin permissions, and tenant guard isolation rules.

## API

<swagger-ui src="../../api/tenants.yaml"/>

## Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `GATEWAY_API_PREFIX` | no | `/v1/api` | Base route prefix exposed by the gateway |

## Errors

| Code | HTTP status | When |
|---|---|---|
| `VALIDATION_ERROR` | 400 | Invalid request parameters or payload |
| `UNAUTHORIZED` | 401 | Missing or invalid bearer token |
| `TENANT_FORBIDDEN` | 403 | Insufficient privileges or tenant guard violation |
| `TENANT_NOT_FOUND` | 404 | Target tenant does not exist |
| `CONFLICT` | 409 | Conflicting state or duplicate operation |

## Run and test locally

```bash
mkdocs build --strict
```

Runtime Fastify routes and Vitest tests under `services/gateway/` will be added once the gateway scaffolding and Feature 12 (`jwt-flow`) are merged into `upstream/main`.

## Limits and known gaps

- Runtime handlers and Vitest tests are pending upstream gateway and `jwt-flow` merge (Draft PR `#311`).

## Related

- Contract: `docs/api/tenants.yaml`
- Pull Request: Draft PR `#311`
- Policy: `docs/CONTRIBUTING-docs.md`
