# Tenant CRUD (Feature 15)

**Service:** `gateway` · **Owner (IMP):** Yann Aymerick, [@AtsaAymerick23](https://github.com/AtsaAymerick23) · **Status:** isolated lab implementation; dependency integration pending

## Purpose

This Fastify lab implements tenant create, list, detail, update, and delete operations while Feature 12 authentication and Feature 16 RBAC are being developed. It uses a deliberately explicit mock identity boundary and process-local storage. The mock header authentication and in-memory repository are development adapters; neither is suitable for deployment.

## Where it fits

```mermaid
flowchart LR
  Client --> Gateway[Fastify Tenant CRUD]
  Gateway --> Mock[Mock identity / role headers]
  Gateway --> Store[(In-memory lab repository)]
  Gateway -. integration later .-> Auth[Feature 12 JWT]
  Gateway -. integration later .-> RBAC[Feature 16 policy]
```

## API

All routes, including health, currently pass through the mock authorization hook.

| Method and path | Behavior |
|---|---|
| `POST /tenants` | Create `{ "name": "North District", "slug": "north-district" }`; slug optional and derived from name. Returns `201` and `Location`. |
| `GET /tenants?limit=50&offset=0` | List sorted by creation time then ID. Limit range 1–100. |
| `GET /tenants/{id}` | Fetch tenant or `404`. |
| `PATCH /tenants/{id}` | Change `name` and/or `status` (`active`, `suspended`). Unknown fields rejected. |
| `DELETE /tenants/{id}` | Hard-delete in the lab; returns `204`. This lifecycle is provisional. |
| `GET /healthz` | Lab health response. |

Send `X-Mock-Subject: lab-admin` and `X-Mock-Role: platform_admin` with `MOCK_AUTH=true`. Missing mock identity yields `401`; other roles yield `403`. Tenant IDs and all data are synthetic. Duplicate slugs yield `409`, invalid fields yield `422`, and missing IDs yield `404`.

## Data model

`Tenant`: UUID `id`, `name` (1–120 chars), normalized unique `slug` (1–80 chars), `status`, `createdAt`, and `updatedAt`. Records live in a module-level `Map`; restarting the process clears them. There is no membership table or cross-service foreign key.

## Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `MOCK_AUTH` | yes | unset (auth denies) | Must equal `true` to enable the lab identity adapter. |
| `PORT` | no | `3000` | HTTP listen port. |

## Errors

| Code | HTTP status | When |
|---|---:|---|
| `unauthorized` | 401 | Mock auth disabled or identity headers missing. |
| `forbidden` | 403 | Mock role is not `platform_admin`. |
| `validation_error` | 422 | Invalid create/update fields or pagination. |
| `slug_conflict` | 409 | Slug already exists. |
| `not_found` | 404 | Tenant ID does not exist. |

## Run and test locally

Requires Node.js 20+ and pnpm, following the Gateway stack guidance in `CONTRIBUTING.md`.

```powershell
cd services/gateway
pnpm install
$env:MOCK_AUTH = 'true'
pnpm dev
```

To run the container lab from the repository root, set `MOCK_AUTH=true` in the shell and run `docker compose up --build gateway-tenant-lab`. The Compose health check calls `/healthz`.

```powershell
Invoke-RestMethod -Method Post http://localhost:3000/tenants `
  -Headers @{ 'X-Mock-Subject'='lab-admin'; 'X-Mock-Role'='platform_admin' } `
  -ContentType 'application/json' -Body '{"name":"North District"}'
```

## Limits and known gaps

- Replace mock headers with Feature 12's verified JWT contract; never accept client-supplied identity headers in deployment.
- Replace the in-memory map with gateway-owned persistent tenant storage and a migration; define slug uniqueness transactionally.
- Confirm Feature 16 policy, tenant creator/list visibility, status lifecycle, and soft versus hard deletion.
- Add contract and isolation coverage, rate limits, production error handling, and Compose/health integration before deployment.
- The mock proves only the CRUD lab's local behavior, not JWT integration or cross-service tenant isolation.

## Related

- [Tenant guide](guides/01-tenant-guide.md)
- [Tenant CRUD overview](tenant-guide.md)
- Stack contract: `CONTRIBUTING.md` (repository root)
- Report format: `.github/imp_example.md` (repository root)
