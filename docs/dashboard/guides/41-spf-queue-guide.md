# SPF Queue and Live Status User Guide (Feature 41)

- **Name:** Abosi Blessing
- **Matricule:** ICTU20234058
- **GitHub Username:** @296Abosi
- **Feature / Role:** Feature 41 — SPF Queue & Live Status (`frontend/dashboard`, DOC)

---

## Purpose

The **SPF (Service Provider Fleet) Queue and Live Status** panel sits alongside the operator map in `frontend/dashboard`. It loads collection requests for the operator's assigned district, allows operators to dispatch new SPF requests for waste locations, and streams live status changes (`REQUESTED` -> `ASSIGNED` -> `IN_PROGRESS` -> `COLLECTED`) over WebSocket without requiring a page reload.

---

## Before you start

* **Account & Role:** Sign in with an `operator`, `supervisor`, or `admin` role belonging to your district (`tenant_id`). Citizens (`citizen`) cannot dispatch SPF requests (`403 FORBIDDEN`).
* **Environment Configuration:** Verify these variables in `.env`:
  * `VITE_API_BASE_URL` (default `http://localhost:8080`) for `GET /v1/api/requests`, `POST /v1/api/requests`, `GET /reports/{report_id}`, and `POST /api/v1/realtime/tickets`.
  * `VITE_REALTIME_URL` (default `ws://localhost:8081`) for the WebSocket stream (`spf_requests` and `waste_reports` topics).
  * `VITE_DASHBOARD_PORT` (default `3000`).
* **Tenant Isolation Rule:** The browser never sends `X-Tenant-Id` or a tenant parameter in WebSocket subscriptions; the gateway derives tenant scope from your token and single-use realtime ticket.

---

## Steps

### 1. Load and inspect the prioritized SPF queue
1. Open the dashboard (`http://localhost:3000`). On startup, the client subscribes to the `spf_requests` and `waste_reports` topics first (buffering incoming events), hydrates the initial list via `GET /v1/api/requests`, and merges buffered events by `event_id` and monotonic `version`.
2. Review queue rows ordered by operational priority:
   * **`REQUESTED` items first**, sorted by waste severity (`overflow` -> `high` -> `moderate` -> `low` -> `empty` -> `unknown`) and then longest wait time (`created_at`).
   * **`ASSIGNED` and `IN_PROGRESS` items next**, showing `assigned_provider` and `eta_minutes` when available.
   * **`COLLECTED` items last** for recent audit visibility.
3. Click any queue row to pan the map to its coordinates and open the corresponding Location Detail Drawer.

### 2. Dispatch a new SPF collection request
1. Select an unrequested waste location on the map (or click **Request SPF** in its detail drawer).
2. Confirm the dispatch modal. The dashboard sends `POST /v1/api/requests` with `{ "location_id": "<location_id>" }`.
3. While submission is in flight, the dispatch button locks to prevent duplicate requests (`409 ACTIVE_REQUEST_EXISTS`).
4. Upon creation, the `request.created` event inserts the new item at the top of the `REQUESTED` queue.

### 3. Monitor live status transitions (`state`)
1. Keep the SPF queue open as fleet providers accept and complete pickups.
2. Incoming `request.state_changed` events on the `spf_requests` topic update each row's `state` badge (`REQUESTED` -> `ASSIGNED` -> `IN_PROGRESS` -> `COLLECTED`), `version`, and ETA in real time.
3. When `state` reaches `COLLECTED`, the paired `waste_report.updated` event on `waste_reports` resets the location's `amount_bucket` to `empty` on both the queue row and the map marker.

### 4. Filter and search the queue
1. Use the **State Filter Tabs** (`All`, `REQUESTED`, `IN_PROGRESS`, `COLLECTED`) to focus on pending dispatches or completed pickups.
2. Use the **Search Box** to filter rows by `location_description`, `location_id`, or `id` without interrupting the live WebSocket subscription.

---

## Verify

1. **Live Event Handling:** Create or update a request and verify that `request.created` and `request.state_changed` update the row's `state` badge within seconds without refreshing the browser.
2. **Duplicate & Stale Event Protection:** Confirm that replayed events with an already-seen `event_id` or lower `version` do not overwrite newer `state` values.
3. **Automatic Reconnect & Gap Recovery:** Simulate a brief socket drop (`1001`); verify the UI displays a reconnecting indicator, requests a fresh ticket, resumes from the last `stream_id` (`resume_from`), and performs a silent REST reload if `resync_required` is returned.
4. **Accessibility:** Confirm that live `state` changes announce via `aria-live="polite"` and all queue rows and filter tabs operate via `Tab` and `Enter`/`Space`.

---

## Troubleshoot

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| Queue is empty on load | Active district has no open requests or token lacks district membership | Switch filter tabs to `All` and verify your district role in `/me/memberships`. |
| Dispatch fails with `409 ACTIVE_REQUEST_EXISTS` | Another operator already created an open request for that `location_id` | Inspect the highlighted existing row in the `REQUESTED` or `IN_PROGRESS` list instead of resubmitting. |
| Live `state` badges stop updating | WebSocket closed with `4401` (expired session) or `4403` (channel forbidden) | Sign in again to renew your session token or verify your role permissions for `spf_requests`. |
| Location bucket stays `overflow` after `state` becomes `COLLECTED` | `waste_report.updated` event was delayed or missed | Trigger a manual refresh or re-open the location drawer to fetch the latest report state. |
