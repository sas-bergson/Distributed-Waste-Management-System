# Tenant CRUD guide (Feature 15)

**Service:** API Gateway · **Owners (DOC):** Yann Aymerick and Tamasang Jesse-Francis · **IMP:** Yann Aymerick and Soufouo Tembe​​g Christian · **Status:** isolated lab implemented; dependency integration and contract review pending

The current Fastify lab, mock contract, and run instructions are documented in the [Tenant CRUD implementation reference](tenant-implementation.md). Its process-local storage and mock-header authentication are development-only.

> This page documents the planned tenant-management capability. The repository currently assigns it to Feature 15 (`feat/obj3/tenant-crud`), dependent on Feature 12 (JWT login & refresh), for Week 3. Endpoint names, persistence, and exact authorization rules must be confirmed against the implementation before this page is marked stable.

## What tenancy means in DWMS

Tenancy lets multiple municipalities or districts use one DWMS deployment while keeping each authority's users and operational data within its own jurisdiction. A **tenant** is the organizational boundary; a **membership** connects a user to a tenant and a role. Tenant CRUD manages tenant records. Membership and role policy belong to Feature 16 (RBAC & membership), while enforcing the boundary on every data access belongs to Feature 17 (tenant isolation proof).

Tenant identity must come from trusted authenticated context and be checked by the server. A client-supplied tenant identifier is not proof of access. Tenant filtering must apply to reads, writes, nested resources, and background/event flows that carry tenant-owned data. A tenant administrator must not gain access to another tenant by changing an identifier.

## Scope and ownership

Feature 15 covers creating, retrieving, updating, listing, and (if approved) deactivating tenant records through the gateway. It does not define user login, membership role semantics, or the complete isolation mechanism. Deletion behavior, tenant slug uniqueness, immutable fields, pagination, and who may create tenants remain contract decisions until agreed with the RBAC and isolation teams.

## Planned request flow

```mermaid
flowchart LR
  A[Authorized operator] -->|HTTPS + access token| G[API Gateway]
  G -->|authenticate and authorize| T[Tenant CRUD]
  T --> D[(Tenant records)]
  G -->|tenant context on protected requests| S[DWMS services]
  S -->|scope every operation| X[Tenant-owned data]
  R[Feature 16: RBAC] -. role policy .-> G
  I[Feature 17: isolation proof] -. verifies boundary .-> S
```

The exact storage owner and internal service boundary are implementation decisions. Services must not query another service's database directly; agree on the tenant context contract and propagation mechanism with service owners.

## Implementation plan: mock first, integrate later

Microservice work proceeds independently. The Tenant CRUD team is not expected to wait for JWT, RBAC, or other dependent services to be completed. Build a local lab and use controlled mocks to represent the contracts those services are expected to provide. Keep mock assumptions visible and replace or adapt them during integration.

1. **Define working assumptions:** draft tenant fields, lifecycle, authorization expectations, error shape, and service boundary. Record open questions; do not block local progress on answers.
2. **Build the lab:** implement Tenant CRUD against a local persistence setup and a mock of the JWT/authentication interface. Mock RBAC decisions or membership data at the boundary needed by the feature. Use fictional users and tenants.
3. **Develop and verify independently:** exercise CRUD success and failure cases, validation, and authorization using deterministic mock responses. Keep mock contracts and setup instructions with the feature so the work is reproducible.
4. **Share the proposed contract:** send the endpoint/payload, identity context, error, and authorization assumptions to the dependency teams for review while implementation continues.
5. **Integrate when dependencies are ready:** connect to the actual JWT and RBAC interfaces, reconcile differences, remove test-only shortcuts, and run integration scenarios with the owning teams.
6. **Prove tenant boundaries:** coordinate with Feature 17 and Feature 15 TEST on cross-tenant read/write attempts and expected denial. Update this guide after implementation with the actual API, schema, configuration, commands, examples, and remaining gaps.

Mock-based checks provide fast feedback on Tenant CRUD behavior; they do not prove compatibility with real dependencies or tenant isolation across services. Those require integration and isolation checks once the relevant components are available.

## Coordination

| Partner | We need from them | They should expect from Tenant CRUD |
|---|---|---|
| Feature 12 — JWT login & refresh | Eventually, the real token claims and authenticated identity contract; until ready, Tenant CRUD uses a local auth mock | Proposed identity inputs and assumptions early, then compatibility findings during integration |
| Feature 16 — RBAC & membership | Eventually, role/membership model and permission decisions; until ready, Tenant CRUD mocks the required authorization boundary | Proposed tenant fields, operations, and role assumptions for review; integration feedback when their interface is ready |
| Feature 17 — tenant isolation proof | Cross-tenant attack cases and the guard/context contract as it develops; local tests can start with mock identities | Stable identifiers, proposed request semantics, and findings from CRUD integration |
| Feature 15 TEST — tenant E2E | Acceptance scenarios and expected outcomes; tests can begin against the documented mock contract | Endpoint/payload proposal, mock setup, and changes as the contract is refined |
| Other service teams | Their expected tenant-context input and ownership boundaries when available | Proposed propagation contract and later integration findings; no assumption that Tenant CRUD alone isolates their data |

Share a short contract proposal early, but continue implementation against the local mock while review is pending. Record unresolved decisions here or in the relevant ADR; label mock behavior clearly so it is not mistaken for a shipped dependency contract.

## Security and behavior checklist

- Require a valid authenticated identity for administrative operations.
- Authorize every operation server-side; never trust a request body/header tenant ID alone.
- Validate and normalize tenant input; define uniqueness and immutable fields.
- Avoid leaking whether another tenant's private resource exists; agree consistent `403`/`404` behavior with the API contract.
- Audit tenant creation, updates, and lifecycle changes where the platform's audit policy requires it.
- Ensure tenant context is preserved or explicitly re-established in asynchronous jobs and events.
- Test cross-tenant access, missing context, forged context, and tenant changes during updates.

## API and data contract

**Not yet finalized.** The API specification should be added under `docs/api/` when paths and schemas are agreed. At minimum, document list/detail/create/update/lifecycle operations, required permissions, validation, pagination, and error responses. Do not copy speculative endpoint examples into client documentation.

## Validation and release

Before the implementation is considered documented, verify this page against the code and tests, link the agreed OpenAPI contract, document local run/test commands, and build the site with `mkdocs build --strict`. The broader tenancy milestone is not safe to call complete until Feature 17 isolation tests pass.

## Related

- Documentation contribution policy: `docs/CONTRIBUTING-docs.md`.
- Group 3 member assignments: `GROUP-THREE-MEMBERS.md` at the repository root.
- Feature catalogue (Group 3 – Tenancy): `SUB_MODULES.md` at the repository root.
- DWMS Objective 3: `README.md` at the repository root.

These repository files are not part of the published MkDocs site, so they are named here without Markdown links. MkDocs strict mode only accepts links to pages included under `docs/`.
