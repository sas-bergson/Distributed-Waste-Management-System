# Dashboard Frontend: SPF Queue & Live Status Guide

## Overview

The **SPF (Service Provider Fleet) Queue & Live Status** view enables district operators to trigger collection requests for high-fill waste locations and monitor real-time dispatch progress across their assigned jurisdiction. Built inside `frontend/dashboard`, it pairs initial REST state hydration from the `requests` service with push updates from the **WebSocket hub** (Feature 36) so operators never rely on manual page refreshes.

---

## Architecture & WebSocket Hub Connection

The SPF interface coordinates two data channels:

1. **Initial Queue Hydration (`requests` REST API):** On dashboard mount or district switch, the client fetches active SPF requests filtered to the authenticated operator's tenant/district scope.
2. **Real-Time Event Stream (WebSocket Hub — Feature 36):** The dashboard opens a persistent WebSocket connection scoped to the operator's jurisdiction to receive live state transitions as soon as a request is created, assigned, or completed.

| Event / State | Trigger | Dashboard UI Behavior |
| :--- | :--- | :--- |
| `REQUESTED` | Operator triggers SPF for a waste location | Notifies SPF, pins marker/badge on the map, and inserts the item into the live queue. |
| `ASSIGNED` / `IN_PROGRESS` | Fleet provider accepts and dispatches collection | Updates queue status badge and active ETA indicator without full re-fetch. |
| `COLLECTED` | SPF marks the waste location as collected | Propagates status to all connected clients within seconds, resolves the queue item, and resets the location's amount bucket to clear. |

### Connection Lifecycle & Re-Sync
* **Automatic Reconnect:** If the WebSocket connection drops, the client backs off exponentially and re-establishes the subscription.
* **Gap Reconciliation:** Immediately upon reconnection, the UI re-queries the `requests` REST endpoint to reconcile any status transitions missed while offline.

---

## SPF Queue List & Priority Sorting

The queue panel renders active collection requests side-by-side with the map viewport so operators can triage urgent pickups quickly:

* **Jurisdiction Scoping:** Queries and WebSocket rooms are strictly isolated by district/tenant; logging in as a second district's operator displays only that jurisdiction's waste locations and SPF requests.
* **Default Sort Order:** Active `REQUESTED` items appear at the top ordered by fill-level severity and wait time (oldest uncollected request first), followed by `IN_PROGRESS` dispatches and recently `COLLECTED` history.
* **Map-to-Queue Synchronization:** Clicking a queue row pans the map to the corresponding waste location and opens its detail drawer; selecting a requested location on the map highlights its matching queue entry.

---

## Live Status Updates & State Transitions

When a user or automated threshold initiates an SPF request:

1. **Request Creation (`REQUESTED`):** Submitting the SPF action for a specific waste location creates a request in `REQUESTED` state, dispatches the SPF notification, and immediately renders the request in both the map overlay and the queue list.
2. **Real-Time Propagation:** As the assigned fleet updates progress, incoming WebSocket payloads patch the local store in place—updating status pills, timestamps, and map marker states across every open operator session within seconds.
3. **Collection Completion (`COLLECTED`):** When the SPF marks the request `COLLECTED`, the dashboard transitions the queue item to completed and resets the waste location's fill/amount bucket back to clear on the map.

---

## Operator Actions & Queue Filtering

Operators can manage and filter the SPF queue directly from the dashboard toolbar:

* **Trigger SPF Dispatch:** Available on waste locations that do not already have an open `REQUESTED` or `IN_PROGRESS` ticket; disables duplicate submission while a request is in flight.
* **Status Filters:** Filter the queue list by `All`, `Requested`, `In Progress`, or `Collected` to focus on pending dispatches or audit recent pickups.
* **District / Zone Search:** Narrow visible queue entries by location ID, street/zone label, or assigned provider without dropping the underlying WebSocket subscription.

---

---

## Module Structure & Environment Configuration

### Key Source Files (`frontend/dashboard`)
* `src/components/spf/SpfQueuePanel.tsx` — Renders the filterable, priority-sorted SPF queue list and status badges.
* `src/components/spf/SpfDispatchModal.tsx` — Handles operator confirmation and duplicate-submission locks when triggering a new SPF request.
* `src/hooks/useSpfWebSocket.ts` — Manages the Feature 36 WebSocket room subscription, exponential backoff reconnects, and REST gap reconciliation.
* `src/store/spfStore.ts` — Holds normalized queue items and patches live status updates (`REQUESTED`, `ASSIGNED`, `IN_PROGRESS`, `COLLECTED`) into the map state.

### Required Environment Variables

| Variable | Description | Example |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Base URL for the `requests` REST service (via API Gateway) | `http://localhost:8080/api` |
| `VITE_WS_HUB_URL` | WebSocket endpoint for the Feature 36 real-time hub | `ws://localhost:8080/ws` |

---

## API & WebSocket Event Contracts

### REST Endpoints (`requests` Service)
* **Hydrate Queue:** `GET /api/requests?districtId=<district_id>&status=ACTIVE`
* **Trigger SPF Request:** `POST /api/requests` with payload `{ "locationId": "loc-1042", "districtId": "dist-03" }`

### WebSocket Event Payload (Feature 36 Hub)
Incoming status transitions arrive on the `district:<district_id>:spf` channel:

```json
{
  "event": "spf.status.updated",
  "requestId": "req-8821",
  "locationId": "loc-1042",
  "districtId": "dist-03",
  "status": "COLLECTED",
  "updatedAt": "2026-12-13T12:45:00Z"
}
```

## Accessibility & Troubleshooting

### Accessibility
* **Live Region Announcements:** Status transitions (`REQUESTED` to `COLLECTED`) announce updates via polite ARIA live regions (`aria-live="polite"`) so screen-reader users receive real-time feedback without focus theft.
* **Keyboard Navigation:** All queue rows, status filter tabs, and dispatch triggers support full `Tab` navigation and `Enter`/`Space` activation with visible focus rings.
* **Color + Text Semantics:** Status badges pair semantic color tokens from `palette.json` with explicit text labels and icons rather than relying on color alone.

### Troubleshooting

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| Queue stays empty after login | Operator token lacks a bound district/jurisdiction claim | Verify the user's tenant/district assignment in the Admin UI (Feature 42) and re-authenticate. |
| Status updates require a manual refresh | WebSocket hub handshake blocked or disconnected | Check the browser Network (`WS`) tab for connection errors and confirm the Feature 36 WebSocket hub endpoint is reachable. |
| Location bucket does not reset after `COLLECTED` | Stale client state or missed `COLLECTED` event payload | Trigger a manual queue sync or verify the `requests` service emitted the `COLLECTED` transition event. |
