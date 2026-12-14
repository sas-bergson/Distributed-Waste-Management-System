# DWMS – Feature 15: Tenant CRUD
## Preliminary Tenancy Architecture and Integration Contract Proposal

| Item | Details |
|---|---|
| Project | Distributed Waste Management System (DWMS) |
| Group | Group 3 – Tenancy |
| Objective | Objective 3 – Cloud service and multi-tenant access |
| Feature | 15 – Tenant CRUD |
| Role | Documentation (DOC) and Implementation (IMP) |
| Planned IMP branch | `feat/obj3/tenant-crud` |
| Planned DOC branch | `docs/obj3/tenant-guide` |
| Document status | Preliminary proposal – for Group 3 review |
| Version | 0.3 |
| Date | 14 December 2026 |

> **Status note:** This document proposes the first major milestone: an agreed Tenancy Architecture & Integration Contract. The ERD, JWT claims, authorization rules, propagation mechanism, API shapes, and test strategy below are design work to review and ratify. They are not claims about implemented behavior. Feature work proceeds in isolation using local labs and mocks; no team needs to wait for a dependency team to finish before starting.

---

## 1. Introduction

DWMS is intended to serve multiple municipalities or districts through a shared platform. Feature 15, Tenant CRUD, manages tenant records and contributes to the tenant identity contract used by authenticated services. A tenant boundary is only effective when identity, membership, authorization, context propagation, and data-access enforcement work together.

This proposal gives the Tenant CRUD, RBAC & membership, tenant-isolation, and test contributors one contract to review. After agreement, the IMP and TEST members can build against deterministic local mocks, then integrate with dependency teams as their components become available. The DOC page will be revised after implementation to describe the actual behavior.

## 2. Tenancy background

A **tenant** is an organizational boundary, such as a municipality or district, whose users and operational data must be separated from other tenants. A **membership** associates a user identity with a tenant and a role. Tenant CRUD owns tenant lifecycle operations; Feature 16 owns membership and role policy; Feature 17 proves that services enforce tenant boundaries. Tenant CRUD alone does not provide complete isolation.

The system must derive authorization context from verified authentication and server-side membership/policy. A client-supplied tenant ID is a selector at most; it is never proof of access. Each service must scope its own records and operations using the trusted context.

## 3. First major milestone: agreed architecture and integration contract

The first milestone is a reviewable, versioned agreement on the six items below. Record decisions and owners before interfaces are considered stable. Unknowns remain explicit rather than becoming accidental implementation commitments.

### 3.1 Tenant and membership ERD

Proposed logical model (physical ownership and schema are to be agreed):

```mermaid
erDiagram
  USER ||--o{ MEMBERSHIP : holds
  TENANT ||--o{ MEMBERSHIP : includes
  TENANT {
    uuid id PK
    string name
    string slug
    string status
    datetime created_at
    datetime updated_at
  }
  MEMBERSHIP {
    uuid id PK
    uuid tenant_id FK
    string user_id
    string role
    string status
    datetime created_at
    datetime updated_at
  }
  USER {
    string id PK
  }
```

This is a conceptual ERD, not a finalized schema. Agree whether `USER` is an external identity reference or a locally owned entity; whether a user may have memberships in multiple tenants; uniqueness constraints for tenant slug and `(tenant_id, user_id)`; membership invitation/disabled states; and tenant deletion versus deactivation. Do not introduce cross-service database foreign keys: service ownership and cross-service calls must follow the DWMS service-boundary rules.

### 3.2 JWT claims and authentication integration

Feature 12 owns login and token issuance. Tenant consumers need a verified user subject and a defined way to resolve the active tenant and membership. Candidate claims for review:

| Claim | Proposed meaning | Decision needed |
|---|---|---|
| `sub` | Stable authenticated user identifier | Confirm issuer and identifier stability |
| `iss`, `aud`, `exp` | Standard issuer, audience, and expiry validation | Confirm values and validation policy with gateway |
| `tenant_id` | Active tenant context, if tokens are tenant-scoped | Decide single active tenant per token vs. membership lookup/selection |
| `roles` / `scope` | Authorization input, if included in token | Define source of truth, freshness, and revocation behavior with RBAC |

These are proposals, not an instruction to place all membership data in a token. Avoid trusting unsigned or unvalidated claims, and avoid long-lived role claims that remain effective after membership revocation. Until Feature 12 supplies a usable contract, Tenant CRUD can use a local mock verifier that emits documented synthetic identities and claim cases.

### 3.3 RBAC permission matrix

Feature 16 owns final role names and policy. This initial matrix identifies decisions to ratify; it intentionally does not assign unapproved permissions.

| Action | Platform administrator | Tenant administrator | Tenant member | Unauthenticated |
|---|---:|---:|---:|---:|
| Create tenant | TBD | TBD | No (proposed) | No |
| List tenants | TBD | Own tenant(s) only (proposed) | Own tenant(s) only (proposed) | No |
| Read tenant detail | TBD | Own tenant (proposed) | Own tenant (proposed) | No |
| Update tenant metadata | TBD | TBD | No (proposed) | No |
| Deactivate/delete tenant | TBD | TBD | No (proposed) | No |
| Manage memberships | TBD | TBD | No (proposed) | No |

For every operation, specify role, tenant scope, and expected denial behavior. Decide whether unauthorized cross-tenant resource access returns `403` or a non-disclosing `404`, consistently with the API contract. The local lab can mock policy decisions while the matrix is under review.

### 3.4 Tenant-context propagation

Proposed trust flow:

```mermaid
sequenceDiagram
  participant C as Client
  participant G as Gateway
  participant A as Auth/RBAC boundary
  participant S as Tenant-aware service
  C->>G: Request + access token
  G->>G: Verify token; derive trusted identity
  G->>A: Resolve membership and permission (contract TBD)
  A-->>G: Authorized tenant context (contract TBD)
  G->>S: Forward request with trusted context
  S->>S: Scope operation to tenant; reject missing/invalid context
  S-->>G: Tenant-scoped result
  G-->>C: Response
```

Agree the internal propagation mechanism (for example, signed internal claims or authenticated gateway headers), its integrity protections, and how services distinguish trusted context from client headers. Specify propagation for HTTP, queued jobs, events, retries, and scheduled work. Services must fail closed when tenant context is required but missing or invalid, and must not query another service's private database.

### 3.5 API contracts

Feature 15 is assigned to the API Gateway in `SUB_MODULES.md` and depends on Feature 12. The concrete public paths and ownership boundary still require agreement. Proposed operation set:

| Operation | Contract decisions |
|---|---|
| Create tenant | Permission, required fields, normalization, uniqueness, response and duplicate error |
| List tenants | Visibility scope, pagination, filtering, sort order |
| Read tenant | ID format, scope, not-found/non-disclosure behavior |
| Update tenant | Mutable fields, concurrency behavior, validation |
| Deactivate tenant | Whether supported, lifecycle consequences, reversibility and audit |
| Membership operations | Owned by Feature 16 unless explicitly agreed otherwise |

The OpenAPI document should be added under `docs/api/` once the teams ratify paths, schemas, errors, and security scheme. Do not publish speculative request examples as a live client contract. API errors should be consistent and must not reveal other tenants' data.

### 3.6 Cross-tenant isolation test strategy

Feature 17 owns the isolation proof; Feature 15 TEST owns CRUD behavior coverage. Agree a shared fixture and threat-case set. At minimum test:

- Tenant A cannot list, read, update, deactivate, or infer Tenant B records by changing path, query, body, or header identifiers.
- Missing, malformed, expired, wrong-audience, or invalidly signed credentials are rejected.
- A valid user without a membership, with a disabled membership, or with an insufficient role is denied.
- Tenant context is preserved through downstream calls, events, background jobs, retries, and nested-resource access.
- Create/update validation cannot reassign records to another tenant or overwrite server-derived identity.
- Tests include both expected denial and checks that no data mutation or side effect occurred.

Run fast unit/contract tests against deterministic mocks during isolated development. Once dependency services are available, run integration tests against their real interfaces; run the cross-service isolation suite in CI before declaring multi-tenant deployment safe. A mock-only pass is not proof of integration compatibility or isolation.

## 4. Scope and responsibilities

### 4.1 Feature 15 scope

Tenant record CRUD and its agreed API behavior, validation, lifecycle, persistence boundary, and contract documentation. Feature 15 does not by itself implement authentication, membership policy, or isolation guards inside every data-owning service.

### 4.2 Group coordination

| Partner | We need / coordinate | They can expect from Tenant CRUD |
|---|---|---|
| Feature 12 – JWT | Token issuer, claims, validation and identity contract when ready | Proposed context requirements; local mock integration while their implementation proceeds |
| Feature 16 – RBAC & membership | Membership ERD, role vocabulary, permission matrix and policy interface | Tenant lifecycle and API proposals for policy alignment; mockable authorization boundary |
| Feature 17 – isolation proof | Threat cases, trusted-context contract and CI expectations | Stable proposed identifiers and request semantics; early mock-backed behavior to target |
| Feature 15 TEST | Acceptance cases and expected error behavior | Contract proposal, deterministic mock lab, and updates as decisions change |
| Other service teams | Tenant-context input and ownership expectations when available | Proposed propagation contract and later integration support |

### 4.3 Work independently, then integrate

No contributor is expected to wait for a dependency team to finish. Build a local lab with mock authentication, membership/policy, and downstream interfaces as needed. Keep mock data fictional, deterministic, and clearly separated from production code. Share the draft contract while implementation proceeds. When dependencies are ready, compare actual interfaces with the mock assumptions, adapt the integration, remove test-only shortcuts, and run joint contract and isolation checks.

## 5. Proposed implementation and documentation sequence

1. Review and agree the six architecture-contract areas in Section 3; record decisions, owners, and unresolved questions.
2. Create the local lab and mocks from the proposed contract; begin CRUD implementation and tests without waiting for dependencies.
3. Evolve API and implementation with review feedback; keep mock assumptions versioned and reproducible.
4. Integrate with JWT, RBAC, and tenant-aware services when available; resolve contract mismatches with the owning teams.
5. Execute CRUD, integration, and cross-tenant isolation suites; address failures before claiming the tenancy milestone complete.
6. Update this document after implementation with actual schemas, OpenAPI links, configuration, commands, observed errors, and test results. Mark stable only after review and CI validation.

## 6. Security and design considerations

- Authenticate and authorize administrative operations server-side.
- Treat tenant identifiers supplied by clients as untrusted input.
- Scope reads and writes at the service that owns the data.
- Define membership revocation and token freshness behavior.
- Preserve trusted tenant context across asynchronous boundaries.
- Audit privileged lifecycle and membership changes according to the agreed platform policy.
- Keep synthetic examples free of credentials and real personal data.

## 7. Open decisions and acceptance criteria

| Decision | Owner(s) to agree | Acceptance evidence |
|---|---|---|
| Tenant/membership ownership, fields, constraints and lifecycle | Tenant CRUD + RBAC | Reviewed ERD and schema ownership statement |
| JWT tenant selection and claim freshness | JWT + Gateway + RBAC | Claim/validation contract and mock cases |
| Role vocabulary and permissions | RBAC + Tenant CRUD | Completed permission matrix with denial semantics |
| Trusted context transport and async propagation | Gateway + service teams + isolation | Written propagation contract and missing-context behavior |
| Public paths, schemas, errors and pagination | Tenant CRUD + TEST | Reviewed OpenAPI contract and acceptance cases |
| Isolation test ownership and CI gate | Isolation + TEST + service teams | Cross-tenant test plan and passing integration evidence |

## 8. Document status

**Preliminary Tenancy Architecture & Integration Contract Proposal – For Group 3 review.** This is the first milestone, not the final post-implementation guide. Until decisions are ratified, all proposed fields and behaviors remain provisional. Implementation-specific documentation will be completed after integration and verification.

## 9. Related

- Group 3 member assignments: `GROUP-THREE-MEMBERS.md` (repository root).
- Feature catalogue – Group 3: Tenancy: `SUB_MODULES.md` (repository root).
- DWMS Objective 3: `README.md` (repository root).
- [DWMS documentation contribution policy](../../CONTRIBUTING-docs.md).
- Documentation writing workflow: `.github/WritingDocs.md` (repository root).
