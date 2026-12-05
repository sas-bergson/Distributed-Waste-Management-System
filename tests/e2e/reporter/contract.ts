/**
 * ASSUMED CONTRACT between the tests and the IMP's feature (43: feat/obj1/fr-form)
 * and the report API (18: feat/obj1/report-api).
 *
 * Neither exists yet. Everything the tests rely on is isolated HERE so that,
 * when IMP merges, only this file needs adjusting. Agree these names with the
 * IMP (open a Discussion) and then update this file.
 */

// --- API ---------------------------------------------------------------
export const REPORT_API = '**/api/v1/reports';          // POST create report
export const IDEMPOTENCY_HEADER = 'idempotency-key';    // Feature 20

// Amount buckets from README "Dimension A".
export const AMOUNT_BUCKETS = ['empty', 'low', 'moderate', 'high', 'overflow'] as const;
export const WASTE_TYPES = ['household', 'plastic', 'organic', 'construction', 'hazardous', 'other'] as const;

// --- data-testid selectors the IMP must expose -------------------------
export const T = {
  form: 'report-form',
  lat: 'report-lat',
  lon: 'report-lon',
  useGps: 'report-use-gps',
  pinDrop: 'report-pin-drop',          // manual fallback (README: "GPS capture plus manual pin-drop")
  amount: 'report-amount',             // <select> of AMOUNT_BUCKETS
  wasteType: 'report-waste-type',      // <select> of WASTE_TYPES
  notes: 'report-notes',
  submit: 'report-submit',
  fieldError: 'field-error',           // one per invalid field, data-field="lat|lon|amount|wasteType"
  toastSuccess: 'toast-success',
  offlineBanner: 'offline-banner',
  queueCount: 'queue-count',           // number of pending reports
  queueItem: 'queue-item',             // data-status="pending|syncing|failed|synced"
} as const;

// IndexedDB the offline queue is stored in. Agree names with the IMP.
export const IDB = { name: 'dwms-reporter', store: 'outbox' } as const;

export const validReport = {
  lat: '3.8480',
  lon: '11.5021',
  amount: 'high',
  wasteType: 'household',
  notes: 'Overflowing skip near market',
};
