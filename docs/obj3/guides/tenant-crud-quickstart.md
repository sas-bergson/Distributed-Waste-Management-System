# Tenant CRUD quickstart (macOS and Linux)

**Feature:** 15, Tenant CRUD · **Group:** 3, Tenancy · **Authors (DOC):** Tamasang Jesse-Francis (@TamasangJesse) and Yann Aymerick (@AtsaAymerick23)

> **Verification status:** this quickstart follows the documented behaviour of the Feature 15 lab and translates its PowerShell examples into `curl`. The commands have **not yet been run end to end on macOS or Linux**, and no real responses are shown. Replace this note with captured outputs after verification.

## Purpose

Create, list, read, update and delete a tenant on a local copy of the Feature 15 lab, using a Terminal on macOS or Linux.

The lab uses mock identity headers and in-memory storage. It is for development only: restarting the server clears all tenants, and the mock headers must never be used in a deployment.

## Before you start

- Node.js 20 or newer.
- pnpm, or Corepack, which ships with Node.js. If `pnpm` is not installed, put `corepack` in front of each `pnpm` command below.
- `curl`, which is preinstalled on macOS and most Linux systems.
- The repository checked out on a branch that contains the lab under `services/gateway`.

## Steps

### 1. Start the lab

```bash
cd services/gateway
pnpm install
MOCK_AUTH=true pnpm dev
```

The server listens on port `3000` by default. Set the `PORT` environment variable to change it. Leave this terminal open and use a second terminal for the next steps.

### 2. Set shortcuts

```bash
BASE=http://localhost:3000
AUTH=(-H "X-Mock-Subject: lab-admin" -H "X-Mock-Role: platform_admin")
```

The lab accepts only the mock role `platform_admin`. All routes, including the health route, pass through the mock authorization hook.

### 3. Check the server

```bash
curl -i "${AUTH[@]}" "$BASE/healthz"
```

### 4. Create a tenant

```bash
curl -i -X POST "$BASE/tenants" "${AUTH[@]}" \
  -H "Content-Type: application/json" \
  -d '{"name":"North District"}'
```

A successful call returns status `201` and a `Location` header. The `slug` is optional and is derived from the name when omitted. Note the tenant `id` in the response for the next steps.

### 5. List tenants

```bash
curl -i "${AUTH[@]}" "$BASE/tenants?limit=50&offset=0"
```

The `limit` must be between 1 and 100. Results are sorted by creation time, then by ID.

### 6. Read one tenant

```bash
curl -i "${AUTH[@]}" "$BASE/tenants/<TENANT_ID>"
```

Replace `<TENANT_ID>` with the `id` from step 4. An unknown ID returns `404`.

### 7. Update a tenant

```bash
curl -i -X PATCH "$BASE/tenants/<TENANT_ID>" "${AUTH[@]}" \
  -H "Content-Type: application/json" \
  -d '{"status":"suspended"}'
```

You can change `name` and `status`. The allowed statuses are `active` and `suspended`. Unknown fields are rejected.

### 8. Delete a tenant

```bash
curl -i -X DELETE "$BASE/tenants/<TENANT_ID>" "${AUTH[@]}"
```

A successful call returns `204`. In the lab this is a hard delete. This lifecycle is provisional, and whether deletion should be soft or hard is still an open decision.

## Verify

- Step 4 returns `201` with a `Location` header.
- Step 5 lists the tenant you created.
- Step 7 returns the tenant with the new `status`.
- After step 8, reading the same ID again returns `404`.

## Troubleshoot

| Symptom | Likely cause |
|---|---|
| `401` on every call | `MOCK_AUTH` is not set to `true`, or the identity headers are missing |
| `403` | The `X-Mock-Role` header is not `platform_admin` |
| `409` | A tenant with the same slug already exists |
| `422` | A field is invalid, an unknown field was sent, or `limit` is outside 1 to 100 |
| `404` | No tenant has that ID, or the server was restarted and in-memory data was cleared |
| Connection refused | The lab is not running, or `PORT` differs from the one in `BASE` |
| `pnpm: command not found` | Use `corepack pnpm` instead of `pnpm` |

## Related

The Tenant CRUD implementation reference page documents the same endpoints, the data model and the Windows PowerShell commands.
