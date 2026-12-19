# Tenancy

DWMS serves several municipalities and districts from one deployment. Each of them is a
**tenant**. Tenancy is the part of the platform that makes sure one district never sees or
changes another district's data, and that a client can never choose its own tenant.

In the context map (Class 02), Tenancy is a **shared kernel**: every service uses the same
tenant headers, errors and rules, defined once in
[`docs/api/common/tenant-guard.yaml`](../api/common/tenant-guard.yaml).

```mermaid
flowchart LR
    Client["Citizen app / dashboard"] -->|"Bearer token"| Gateway
    Gateway -->|"X-Tenant-Id from the token"| Locations
    Gateway --> Requests
    Gateway --> Map
    Gateway --> Realtime
    Locations -. "is the tenant active?" .-> Registry["Tenant registry (Feature 15)"]
    Requests -.-> Registry
    Map -.-> Registry
    Realtime -.-> Registry
```

## Features in this group

| Feature | What it delivers | IMP | TEST | DOC |
|---|---|---|---|---|
| 15 — Tenant CRUD | The tenant registry: create, read, update and suspend tenants | @ChristianTembeg | @Toko12pro1, @ngokomanuel | @AtsaAymerick23 |
| 16 — RBAC & membership | Roles and which users belong to which tenant | @IanSeun | @Vislaren | @francescaokala |
| 17 — Tenant isolation proof | The guard every service runs, and the CI suite that proves isolation | @adrien-tello | @theevven | @co-joel |

Roles and owners are taken from the module claims in GitHub Discussions.

## Pages

- [Try the tenant guard](try-the-guard.md): an interactive page that runs the real Feature 17
  guard in your browser. Send requests as different districts, or run the whole isolation suite.
- [Tenant isolation guard (Feature 17)](reference/tenant-isolation.md): how the guard works, the
  rules G1–G7, the errors, and how to run the isolation suite.
- [Tenant guard API reference (Feature 17)](reference/tenant-guard-api.md): the headers, error
  responses and library functions other services use, with examples.

!!! note "For the other Tenancy modules"
    Add your page next to this one: an implementation reference in `docs/tenancy/reference/`,
    a guide in `docs/tenancy/guides/`, and link it in the list above. Run
    `mkdocs build --strict` before pushing (see the documentation policy).
