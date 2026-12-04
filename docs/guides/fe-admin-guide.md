# Dashboard Frontend: Admin & Analytics UI Guide

## Overview

The **Admin & Analytics UI** provides municipality administrators and district supervisors with centralized controls for multi-tenant governance, operator role assignment, and operational performance reporting. Built inside `frontend/dashboard`, it integrates directly with the **tenant CRUD** endpoints (Feature 15) and aggregates telemetry across waste locations and SPF collection workflows.

---

## Architecture & Tenant CRUD Integration

The Admin module connects the dashboard interface to the backend tenant and identity services using scoped REST requests:

1. **Tenant Registry Hydration (Feature 15 API):** On admin route mount, the client loads configured municipalities, districts, and service zones along with their active capacity quotas and status flags.
2. **Optimistic & Validated Mutations:** Creating, updating, or archiving a tenant/district dispatches validated payloads to the tenant CRUD endpoints and refreshes the local admin store upon confirmation.

| Operation | HTTP Action | Dashboard UI Behavior |
| :--- | :--- | :--- |
| List Tenants & Districts | `GET` tenant collection | Populates the searchable tenant directory and district hierarchy table. |
| Create Tenant / District | `POST` tenant payload | Validates jurisdiction boundaries and appends the newly provisioned tenant record. |
| Update Tenant Settings | `PATCH` / `PUT` tenant ID | Updates district metadata, alert thresholds, or active service status in place. |
| Deactivate / Archive Tenant | `DELETE` / status toggle | Prompts confirmation, suspends active operator dispatch for that scope, and retains historical audit logs. |

---

## Tenant & User Management Workflows

Administrators manage organizational boundaries and operator permissions through two coordinated views:

* **District & Zone Configuration:** Define district names, geographic bounds, and fill-level alert thresholds so incoming citizen reports and waste locations route automatically to the right jurisdiction.
* **Operator & SPF Role Assignment:** Assign users to specific tenant/district scopes and roles (`Admin`, `District Operator`, `SPF Coordinator`) so operators see only their assigned jurisdiction's waste locations and SPF queue (Objective 3).
* **Account Status Controls:** Activate, suspend, or reassign operator accounts without losing historical collection records.

---

## Analytics Dashboards & KPI Metrics

The Analytics view aggregates operational metrics across selected date ranges and district filters:

* **Collection Turnaround Time:** Tracks median and 95th-percentile duration from `REQUESTED` to `COLLECTED` across SPF providers.
* **Fill-Level & Hotspot Trends:** Highlights recurring high-fill waste locations and peak reporting windows to support route and bin capacity planning.
* **Jurisdiction Comparison & Export:** Allows supervisors to compare resolution rates across districts and export filtered summary tables (`CSV` / `JSON`) for municipal reporting.

---

## Role-Based Access & Audit Controls

Strict tenant isolation and traceability protect administrative operations:

* **Route & Component Guards:** Non-admin sessions are prevented from accessing `/admin` routes and mutation controls; API requests enforce server-side role and tenant claims on every call.
* **Jurisdiction Isolation:** District-level supervisors can view analytics and operators only within their bound tenant scope, while global municipality admins can inspect cross-district rollups.
* **Audit Trail Logging:** Every tenant creation, threshold change, and role update records the acting user ID, timestamp, target resource, and before/after summary in the audit log table.

---

## Accessibility & Troubleshooting

### Accessibility
* **Keyboard-Accessible Data Tables & Modals:** All tenant directory rows, pagination controls, confirmation dialogs, and form inputs support full `Tab` navigation, `Escape` dismissal, and visible focus indicators.
* **Form Validation & Error Announcements:** Inline field errors bind via `aria-describedby` and announce validation summaries via `aria-live="assertive"` so screen-reader users can resolve input issues immediately.
* **Semantic Chart & Badge Alternatives:** KPI cards and trend charts include structured summary tables and text labels alongside `palette.json` status colors.

### Troubleshooting

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| Admin navigation tab is hidden or redirects to map | Authenticated user lacks the `Admin` role claim | Confirm the user's role assignment in the identity/tenant service and refresh the session token. |
| Newly created district does not appear in operator dropdowns | Stale client cache or missing geographic boundary metadata | Reload the tenant directory and verify the district record includes valid jurisdiction coordinates/IDs. |
| Analytics KPI charts show zero metrics | Selected date range or district filter has no completed `COLLECTED` events | Expand the date window or switch the jurisdiction filter to `All Districts` to verify telemetry ingestion. |
