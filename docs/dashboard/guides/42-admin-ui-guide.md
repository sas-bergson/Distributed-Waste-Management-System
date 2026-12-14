# Admin and Analytics UI User Guide (Feature 42)

- **Name:** Abosi Blessing
- **Matricule:** ICTU20234058
- **GitHub Username:** @296Abosi
- **Feature / Role:** Feature 42 — Admin & Analytics UI (`frontend/dashboard`, DOC)

---

## Purpose

The **Admin and Analytics UI** (`frontend/dashboard`) provides authorized staff with role-scoped controls to manage district team members and roles (Feature 16, `#174`), administer tenant/district lifecycle states including suspend and reactivate workflows (Feature 15, `#311`), and inspect waste-volume analytics across palette buckets (Feature 45, `#149`) while enforcing strict tenant isolation (Feature 17, `#264`).

---

## Before you start

* **Permissions & Role Matrix:** Access to `/admin/members`, `/admin/tenants`, and `/admin/analytics` depends on your role in `/me/memberships`:

```mermaid
flowchart TD
    U["Signed-in user"] --> R{"Role in the tenant<br/>(/me/memberships)"}
    R -->|platform admin| P["All districts<br/>Suspend, reactivate, delete"]
    R -->|admin| A["Read members<br/>Change roles<br/>Rename own district<br/>Analytics, any district (T10)"]
    R -->|operator| O["Read members<br/>Analytics, own district"]
    R -->|field_agent| F["Read members<br/>Analytics refused (403)"]
    R -->|citizen| C["Access denied"]
    A --> G["Never below one admin (409)"]
```

* **Identity Headers:** The browser never sends `X-Tenant-Id` or `X-User-Id` directly; the API Gateway strips client identity headers and injects verified claims from your JWT.
* **Environment Configuration:** Ensure `VITE_API_BASE_URL` (default `http://localhost:8080`) points to the API Gateway.

---

## Steps

### 1. Manage district members and roles (`/admin/members`)
1. Open **Admin -> Members** (`/admin/members`). The page resolves your active `tenant_id` from `/me/memberships` and loads only members of your district.
2. If you hold `operator` or `field_agent`, inspect the member directory in **read-only mode** (mutation controls are hidden).
3. If you hold `admin`:
   * Select a member's role dropdown (`admin`, `operator`, `field_agent`, `reporter`, `citizen`) to send `PATCH /tenants/{tenantId}/members/{userId}` with body `{ "role": "<new_role>" }`.
   * Keep at least one `admin` in every district; attempting to demote or remove the last `admin` returns `409 last_admin` and leaves the role unchanged.

### 2. Manage tenants and suspend/reactivate lifecycle (`/admin/tenants`)
1. Open **Admin -> Tenants** (`/admin/tenants`).
   * A **district `admin`** sees only their own district and can rename it (`PATCH /tenants/{tenantId}` with `{ "name": "<new_name>" }`, never `status`).
   * A **`platform_admin`** sees all districts and controls full lifecycle transitions (`active` -> `suspended` -> `active` or `deleted`):

```mermaid
stateDiagram-v2
    [*] --> active: create
    active --> suspended: POST /suspend
    suspended --> active: POST /reactivate
    suspended --> deleted: DELETE (soft)
    deleted --> [*]
```

2. **Suspend an active district (`platform_admin`):** Click **Suspend**, enter a suspension reason, and confirm to call `POST /tenants/{tenantId}/suspend` with `{ "reason": "<reason>" }`.
3. **Reactivate a suspended district (`platform_admin`):** Click **Reactivate** on a `suspended` row to call `POST /tenants/{tenantId}/reactivate`, restoring the tenant to `active` and clearing `suspended_reason`.
4. **Soft-delete a suspended district (`platform_admin`):** Click **Delete** (available only after the tenant is `suspended`) and confirm to call `DELETE /tenants/{tenantId}`. The district remains listed with status `deleted` to preserve cross-service referential integrity.

### 3. Inspect waste-volume analytics (`/admin/analytics`)
1. Open **Admin -> Analytics** (`/admin/analytics`) as an `operator` or `admin` (`field_agent` and `citizen` receive `403 FORBIDDEN`).
2. Review the summary cards and charts:
   * **Bucket Counts:** Location totals across every palette v2.0.0 bucket (`empty`, `low`, `moderate`, `high`, `overflow`, `unknown`).
   * **Overflow Share & Data Age:** Percentage of locations in `overflow` (`overflow_share`) and the snapshot timestamp (`data_as_of`).
3. **Cross-District Inspection (`admin` only, rule T10):** Use the **District Picker** at the top of the Analytics page to query another district's `tenant_id`. Non-admin `operator` sessions never see the district picker and remain locked to their own district.

---

## Verify

1. **Last-Admin Safeguard:** Attempt to change the sole `admin` in a district to `operator`; confirm a `409` error banner appears and the user remains `admin`.
2. **Lifecycle Transition Enforcement:** As `platform_admin`, suspend an `active` district (`POST .../suspend`), reactivate it (`POST .../reactivate`), and confirm **Delete** is disabled until the district is in `suspended` state.
3. **Concurrent Edit Conflict (`409 tenant_conflict`):** If another administrator modifies a tenant first, verify the UI displays the conflict error and reloads the current tenant state.
4. **Analytics Outage Recovery (`503`):** When the analytics read model returns `503`, confirm a **Retry** button appears and reloads the metrics once the service recovers.

---

## Troubleshoot

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| "Access denied" shown on `/admin/members` or `/admin/tenants` | Signed-in user holds `citizen` (or `operator`/`field_agent` on `/admin/tenants`) | Sign in with an `admin` account for your district or `platform_admin` for cross-district lifecycle actions. |
| Suspend, Reactivate, and Delete buttons are missing on `/admin/tenants` | Account is a district-scoped `admin` rather than `platform_admin` | District admins may only rename (`PATCH`) their own district; escalate lifecycle changes to a `platform_admin`. |
| `409 tenant_conflict` error when suspending or deleting a district | Another administrator changed the district's state concurrently | Allow the table to reload the latest status (`active`, `suspended`, or `deleted`) before retrying the valid next transition. |
| Analytics displays `503` service unavailable banner | Analytics read model has not completed its initial poll or auth keys are unavailable | Click **Retry** after a few seconds or verify `GET /api/v1/analytics/healthz`. |
