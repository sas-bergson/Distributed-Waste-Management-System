# Feature 41 E2E Tests — SPF Queue & Live Status (`test/obj3/fe-spf-e2e`)

End-to-end and contract test suite for **Feature 41 (`frontend/dashboard`)**, written against:
- [`docs/guides/fe-spf-guide.md`](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/125) (Feature 41 DOC)
- [`docs/api/realtime.yaml`](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/193) (Feature 36 WebSocket Hub)
- `README.md` (Project Objectives, Glossary, Palette Spec)

## What Is Tested (Failing-First Contract for `41/IMP`)

1. **`spf-queue.spec.ts`**
   - Initial REST queue hydration from `/api/v1/requests`, sorted by status (`REQUESTED` → `IN_PROGRESS` → `COLLECTED`), fill severity, and oldest wait time.
   - Dispatching an SPF request (`POST /api/v1/requests`) and disabling duplicate in-flight submissions.
   - Status tab filtering (`ALL`, `REQUESTED`, `IN_PROGRESS`, `COLLECTED`) and district/zone search.
   - Map-to-queue synchronization (selecting a queue row opens the location detail drawer).
2. **`spf-live-status.spec.ts`**
   - Live WebSocket transitions (`REQUESTED` → `IN_PROGRESS` with ETA → `COLLECTED`) without page refresh, including resetting the waste location's amount bucket to `EMPTY`.
   - Automatic WebSocket reconnect with REST gap reconciliation.
   - Multi-tenant / jurisdiction isolation (events for another `districtId` are ignored).
   - Accessibility: `aria-live="polite"` status announcements and keyboard navigation (`Enter`).

## Running Locally

```bash
cd tests/e2e/dashboard/fe-spf
npm install
npx playwright test --list   # verify test discovery
DASHBOARD_URL=http://localhost:5174 npm test
```

*(Until `41/IMP` implements `frontend/dashboard`, these tests are expected to fail — fulfilling the `SUB_MODULES.md` first deliverable for the `TEST` role.)*
