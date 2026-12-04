# Dashboard Frontend: Map View & Filters Guide

## Overview

The **Map View & Filters** interface serves as the primary geospatial workspace in `frontend/dashboard`, allowing municipality operators and supervisors to monitor waste locations, fill levels, and active collection requests across their jurisdiction. It integrates with the **viewport query endpoint** (Feature 24) to load clustered and individual waste markers dynamically as the user pans and zooms.

---

## Architecture & Viewport Data Loading

The map component separates base map rendering from live waste-location telemetry:

1. **Debounced Bounding-Box Queries (Feature 24 API):** Whenever the map viewport moves (`moveend` / `zoomend`), the client sends the current bounding box (`minLng`, `minLat`, `maxLng`, `maxLat`), zoom level, and active filter parameters to the viewport endpoint.
2. **Server-Driven Clustering vs. Individual Pins:** At low zoom levels, the backend returns aggregated cluster counts and severity rollups; at street-level zoom, it returns individual waste location records with fill buckets and active SPF status.

| Zoom Tier | Rendered Representation | Primary Operator Action |
| :--- | :--- | :--- |
| City / District (Low Zoom) | Clustered markers with total count and severity ring | Identify high-density hotspots and zoom into priority neighborhoods. |
| Neighborhood (Mid Zoom) | Sub-clusters and high-severity individual pins | Compare fill-level distribution across adjacent zones. |
| Street / Block (High Zoom) | Individual waste location markers with status badges | Inspect location details, review citizen reports, and trigger SPF dispatch. |

---

## Map Controls, Clustering & Marker Details

Operators interact with waste locations directly on the map canvas:

* **Cluster Expansion:** Clicking a cluster smoothly zooms and centers the viewport onto that cluster's bounding bounds until individual markers resolve.
* **Location Detail Drawer:** Selecting an individual marker opens a side drawer displaying the location ID, street/zone label, current fill/amount bucket, recent citizen report timestamps, and active SPF request state.
* **Jurisdiction Isolation:** All viewport queries are scoped to the authenticated operator's assigned district/tenant, ensuring operators see only waste locations within their authorized jurisdiction.

---

## Filtering & Layer Controls

The filter bar overlays the top of the map viewport and updates query parameters without resetting the user's current map center:

* **Fill / Amount Bucket Filter:** Toggle visibility across severity buckets (`Clear / Low`, `Moderate`, `High / Overflowing`) to focus on bins requiring immediate attention.
* **SPF Status Filter:** Filter locations by collection status (`Unrequested`, `Requested`, `In Progress`, `Collected`) to coordinate with the live SPF queue (Feature 41).
* **Time Window & Zone Search:** Narrow displayed markers by recent report recency or jump directly to a specific district, street, or location ID.

---

## Real-Time Updates & SPF State Synchronization

The map view stays synchronized with live collection workflows (Objective 3):

* **SPF Dispatch Highlighting:** When an operator triggers an SPF request for a waste location, its map marker immediately updates with a `REQUESTED` badge and links to the live SPF queue.
* **Collection Reset (`COLLECTED`):** When an SPF provider marks a location `COLLECTED`, the WebSocket update resets the location's amount bucket to clear on the map without requiring a manual page reload.

---

## Accessibility & Troubleshooting

### Accessibility
* **Keyboard Map Navigation & List Parity:** Operators can pan/zoom with keyboard shortcuts (`+`, `-`, arrow keys) or switch to an accessible tabular list view of visible viewport locations with full `Tab` and `Enter` support.
* **Color + Shape/Text Semantics:** Marker severity and SPF status badges pair `palette.json` semantic tokens with distinct icons and ARIA labels rather than relying on color alone.
* **Screen-Reader Viewport Summaries:** Filter changes and cluster expansions announce updated visible location counts via polite ARIA live regions (`aria-live="polite"`).

### Troubleshooting

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| Map loads tiles but shows zero waste markers | Active filters exclude all locations or operator lacks a bound district | Click **Reset Filters** in the toolbar and verify the operator's district assignment in the Admin UI (Feature 42). |
| Markers lag or duplicate while panning quickly | In-flight viewport requests resolving out of order | Ensure request cancellation (`AbortController`) is active on bounding-box changes and refresh the view. |
| Marker stays red after SPF marks it `COLLECTED` | Missed WebSocket state event or stale client cache | Re-pan slightly to trigger a fresh viewport query and verify WebSocket hub connectivity (Feature 36). |
