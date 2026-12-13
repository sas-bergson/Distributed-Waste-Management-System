# RBAC and Membership Tests — Feature 16

**Group:** Tenancy · **Role:** TEST · **Owner:** Vislaren  
**Test branch:** `test/obj3/rbac-matrix` · **Status:** Initial test drafted; execution pending gateway scaffold

## Purpose

This page records the Feature 16 authorization cases and how to run them. The expected behavior follows the proposed [Feature 16 contract in PR #174](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/174). It is a contract proposal, so provisional choices below must be updated if maintainers change the shared API or role definitions.

## Provisional values used by the first test

| Open decision | Temporary test value |
|---|---|
| Non-admin role | `operator`, as listed in PR #174; replace if issue #197 chooses another canonical role |
| Tenant and user IDs | UUIDs, matching PR #174's schemas |
| Idempotency header | `Idempotency-Key`, as currently written in PR #174 |
| Successful role-change response | `200` with the updated membership, as currently written in PR #174 |
| Active tenant rule | Request `{tenantId}` must match authenticated `X-Tenant-Id`; otherwise return `403` until tenant switching is agreed |

These are working assumptions, not settled system-wide conventions.

## Initial 48-hour test

`services/gateway/tests/rbac.membership.test.ts` checks that an authenticated `operator` in a tenant cannot add another user to that tenant. The request must return `403` with error code `forbidden`; the error's `request_id` must match the `X-Request-Id` response header; and the denied attempt must not create a membership.

The test obtains a bearer token through the gateway login route. It does not set identity headers supplied by the client. The gateway contract says the gateway derives and injects `X-User-Id` and `X-Tenant-Id` after authentication.

## RBAC matrix to expand

| Caller and action | Expected result |
|---|---:|
| Authenticated user lists available roles | `200` |
| Member lists memberships in their active tenant | `200` |
| Non-member requests another tenant's memberships | `403` |
| Non-admin adds a member | `403` |
| Non-admin changes another member's role | `403` |
| Member removes their own membership | `204`, no response body |
| Admin removes another member | `204`, no response body |
| Last admin removes themself | `409` (`last_admin`) |
| Last admin demotes themself | `409` (`last_admin`) |

All error cases should assert the error envelope and request ID. Tests that create or update membership should also verify that denied or conflicting operations leave state unchanged.

## Run the tests

The Feature 12 gateway PR documents this command for the gateway Vitest suite:

```bash
pnpm --dir services/gateway test
```

Run it after the gateway source, package manifest, and test harness are present on this branch. The current Feature 16 TEST branch has no `services/gateway/` directory yet, so this command cannot be run against the current branch as-is.

## Results and limitations

- **Status:** Test drafted; not executed on this branch.
- **Passing/failing cases:** No runtime result claimed. The test cannot yet reach the RBAC route because the gateway scaffold is absent here.
- **Next step:** Integrate with the gateway test scaffold and membership route, then run the command above. The initial behavior assertion should fail on an implementation that allows the operator write and pass after the authorization rule is enforced.
- **Related work:** [Feature 16 contract PR #174](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/174); shared role names tracked in [issue #197](https://github.com/sas-bergson/Distributed-Waste-Management-System/issues/197).

Feature 17 owns the broader cross-service tenant-isolation proof. These cases stay focused on Feature 16 membership endpoints and role checks.
