/**
 * ASSUMED CONTRACT between the tests and the implementer's feature
 * (43: feat/obj1/fr-form). Everything the tests rely on is isolated HERE.
 *
 * Sources of truth (do not invent values, copy them from these):
 *  - docs/api/locations.yaml      Feature 18, report API (services/locations/app/schemas.py)
 *  - docs/api/reporter-pwa.yaml   Feature 44, reporter PWA / offline queue contract
 *
 * Only the data-testid names below are still assumptions: agree them with the
 * implementer and update this file.
 */

// --- API (via the gateway) ---------------------------------------------
export const REPORT_API = '**/v1/api/locations/reports';   // POST create report
export const IDEMPOTENCY_HEADER = 'idempotency-key';       // header name as read by Feature 20 (services/locations/app/idempotency.py, PR #182); value = QueuedReport.local_id

export const AMOUNT_BUCKETS = ['empty', 'low', 'moderate', 'high', 'overflow'] as const;
export const WASTE_TYPES = [
  'household', 'plastic', 'organic', 'construction',
  'electronic', 'hazardous', 'mixed', 'other',
] as const;
export const LOCATION_SOURCES = ['gps', 'manual_pin'] as const; // 'sensor' is IoT-only, users cannot send it
export const DESCRIPTION_MAX = 500;

/** POST body keys allowed by the API (ReportCreate has extra="forbid"). */
export const ALLOWED_PAYLOAD_KEYS = [
  'latitude', 'longitude', 'accuracy_m', 'location_source',
  'amount_bucket', 'waste_type', 'description', 'observed_at',
] as const;

// --- data-testid selectors the implementer must expose -----------------
export const T = {
  form: 'report-form',
  latitude: 'report-latitude',
  longitude: 'report-longitude',
  useGps: 'report-use-gps',
  pinDrop: 'report-pin-drop',          // manual fallback (README: "GPS capture plus manual pin-drop")
  amount: 'report-amount',             // <select> of AMOUNT_BUCKETS
  wasteType: 'report-waste-type',      // <select> of WASTE_TYPES
  description: 'report-description',
  submit: 'report-submit',
  fieldError: 'field-error',           // data-field = a payload key: latitude|longitude|amount_bucket|waste_type|description
  toastSuccess: 'toast-success',
  offlineBanner: 'offline-banner',
  queueCount: 'queue-count',           // number of unsynced reports
  queueItem: 'queue-item',             // data-status = QueuedReport.state: pending|syncing|failed|synced
} as const;

// --- IndexedDB outbox (QueuedReport in reporter-pwa.yaml) --------------
// record: { local_id (ULID), payload, queued_at, state, attempts }
export const IDB = { name: 'dwms-reporter', store: 'outbox' } as const; // names still to agree with the implementer
export const ULID_RE = /^[0-9A-HJKMNP-TV-Z]{26}$/;

export const validReport = {
  latitude: '3.8480',
  longitude: '11.5021',
  amount_bucket: 'high',
  waste_type: 'household',
  description: 'Overflowing skip near market',
};
