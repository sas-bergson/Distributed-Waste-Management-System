# Map View and Filters User Guide (Feature 40)

- **Name:** Abosi Blessing
- **Matricule:** ICTU20234058
- **GitHub Username:** @296Abosi
- **Feature / Role:** Feature 40 — Map View & Filters (`frontend/dashboard`, DOC)

---

## Purpose

The **Map View and Filters** workspace in `frontend/dashboard` enables district operators and supervisors to monitor waste locations, fill-amount buckets, road conditions, and active Service Provider Fleet (SPF) collection requests across their assigned jurisdiction. It combines server-driven viewport clustering (Feature 24) with accessible color-and-shape styling from **palette v2.0.0** (Feature 25, `#243`) and live WebSocket updates (Feature 36).

---

## Before you start

* **Account & Role:** Sign in with an active `operator`, `supervisor`, or `admin` account scoped to your district (`tenant_id`).
* **Environment Configuration:** Ensure `frontend/dashboard` is configured with:
  * `VITE_API_BASE_URL` (default `http://localhost:8080`) for viewport queries and report details.
  * `VITE_REALTIME_URL` (default `ws://localhost:8081`) for live map state updates.
  * `VITE_DASHBOARD_PORT` (default `3000`).
* **Palette Contract:** All map markers and road overlays follow `services/map/style/palette.json` (`v2.0.0`), encoding both color and shape/pattern so the legend remains legible in greyscale.

---

## Steps

### 1. Navigate and inspect clusters vs. individual markers
1. Open the dashboard map view (`http://localhost:3000`).
2. Pan or zoom across your district. Each `moveend` or `zoomend` event sends a debounced bounding-box query (`minLng`, `minLat`, `maxLng`, `maxLat`, and `zoom`) scoped to your tenant.
3. At **city/district zoom**, click any cluster badge to zoom smoothly into its bounds until individual waste-location markers appear.
4. At **street/block zoom**, click an individual marker to open the **Location Detail Drawer**, which displays the location ID, `location_description`, current `amount_bucket`, recent citizen reports, and active SPF request `state`.

### 2. Read waste-amount markers and road conditions (Palette v2.0.0)
Each waste marker encodes fill level using **fill color, size, and glyph shape**, while road segments encode surface condition using **stroke color, width, and dash pattern**:

| Amount Bucket ID | Legend Label | Fill Range | Fill Hex | Outline Hex | Size (px) | Marker Glyph |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `empty` | Clear | `0-10 %` | `#2E7D32` | `#FFFFFF` | `10` | `circle` |
| `low` | Low | `11-40 %` | `#F9A825` | `#1A1A1A` | `12` | `triangle` |
| `moderate` | Moderate | `41-70 %` | `#EF6C00` | `#1A1A1A` | `14` | `square` |
| `high` | High | `71-90 %` | `#C62828` | `#FFFFFF` | `16` | `diamond` |
| `overflow` | Overflow | `> 90 %` or flagged | `#6A1B9A` | `#FFFFFF` | `18` | `hexagon` |
| `unknown` | Unknown / stale | No report within `168` h TTL | `#9E9E9E` (`0.5` opacity) | `#1A1A1A` | `10` | `circle-hollow` |

| Road Condition ID | Legend Label | Stroke Hex | Width (px) | Line Pattern | Dash Array |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `good` | Good / paved | `#1B5E20` | `3` | `solid` | None |
| `degraded` | Degraded | `#C86A00` | `3` | `dashed` | `[6, 4]` |
| `unpaved` | Unpaved / dirt track | `#6D4C41` | `3` | `dotted` | `[1, 3]` |
| `impassable` | Impassable / blocked | `#B71C1C` | `4` | `cross-hatch` | Hatch (`1` px width, `3` px gap) |

### 3. Filter visible locations without losing your map position
1. **Amount Bucket Filter:** Toggle individual buckets (`empty`, `low`, `moderate`, `high`, `overflow`, `unknown`) in the top filter bar to isolate priority locations.
2. **SPF State Filter:** Filter markers by collection request `state` (`REQUESTED`, `ASSIGNED`, `IN_PROGRESS`, `COLLECTED`, or unrequested) to coordinate with the SPF queue.
3. **Zone & Location Search:** Enter a location ID or street description in the search box to jump directly to matching markers while keeping your active filters intact.

### 4. Dispatch an SPF request directly from a marker
1. Click a `high` or `overflow` marker to open its Location Detail Drawer.
2. Click **Request SPF** to submit `POST /v1/api/requests` for that `location_id`.
3. Confirm that the marker immediately displays an active `REQUESTED` badge and highlights the corresponding row in the SPF queue.

---

## Verify

1. **Legend & Contrast Parity:** Confirm that every rendered marker displays both its palette v2.0.0 color and its distinct geometric glyph (`circle`, `triangle`, `square`, `diamond`, `hexagon`, or `circle-hollow`), and degraded roads render in `#C86A00` dashed strokes.
2. **Tenant Scoping:** Confirm that zooming out shows waste locations only within your authenticated district (`tenant_id`), with no markers from neighboring districts.
3. **Live Collection Reset:** When an active SPF request transitions to `COLLECTED`, verify that the location's `waste_report.updated` event resets its marker bucket to `empty` (`#2E7D32`, `circle`) without a manual page refresh.
4. **Keyboard & Screen-Reader Parity:** Confirm that you can pan/zoom using `+`, `-`, and arrow keys, navigate visible locations via `Tab` and `Enter`, and hear updated counts via `aria-live="polite"`.

---

## Troubleshoot

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| Map loads base tiles (`#F2F0EB`) but displays zero markers | Active filters hide all buckets or the user lacks a district membership | Click **Reset Filters** in the toolbar and verify your role assignment in `/me/memberships`. |
| Markers appear grey and hollow (`#9E9E9E`, `circle-hollow`) | Latest citizen report is older than the `168`-hour staleness TTL | Submit or await a fresh location report to restore the active fill bucket. |
| Markers lag or duplicate during rapid panning | Out-of-order viewport responses | Confirm `AbortController` cancels in-flight bounding-box queries on `moveend` and pan slightly to refresh. |
| Marker keeps its `REQUESTED` badge after collection | Missed WebSocket `request.state_changed` or `waste_report.updated` frame | Check WebSocket connectivity to `VITE_REALTIME_URL` and trigger a manual map refresh. |
