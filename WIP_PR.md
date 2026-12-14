WIP pull request draft
Title: docs(obj3): WIP Tenant CRUD architecture and integration contract

Head branch: docs/obj3/Yann_Aymerick_Atsa_Atsa/tenant-guide
Base branch: docs/obj3/tenant-guide
Status: Work in Progress

## Summary

WIP: Add preliminary Feature 15 Tenant CRUD documentation and propose the first major milestone: an agreed Tenancy Architecture & Integration Contract.

The proposal covers:
- Tenant and membership ERD
- JWT claims and authentication integration
- RBAC permission matrix
- Tenant-context propagation
- API contracts
- Cross-tenant isolation test strategy

It also documents mock-first development so teams can progress in local labs while dependencies are being built, followed by integration when those dependencies are ready.

## Contributors

- **Author:** Yann Aymerick — AtsaAymerick23 — ICTU20234036
- **Collaborator:** Jesse-Francis Tamasang — TamasangJesse — ICTU20233738

## Objective(s)

- [ ] 1 — Collect waste-location information
- [ ] 2 — Color-coded map of waste amount and road condition
- [x] 3 — Cloud service and real-time SPF requests

## WIP status

This PR is open for early review of the documentation structure and proposed architecture contract. The ERD, claims, permissions, propagation mechanism, and API operations remain provisional pending Group 3 agreement and implementation.

## Validation

- [x] `python -m mkdocs build --strict`
- [ ] CI check passes
- [ ] Group 3 architecture and integration contract reviewed