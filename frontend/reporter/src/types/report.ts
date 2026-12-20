// Copied from the API contracts (do not invent values):
//  - docs/api/locations.yaml     Feature 18, report API (PR #95)
//  - docs/api/reporter-pwa.yaml  Feature 44, reporter PWA / offline queue (PR #126); its QueuedReport
//    record (local_id, payload, queued_at, state, attempts) is added with the offline PR

export const AMOUNT_BUCKETS = ["empty", "low", "moderate", "high", "overflow"] as const;
export type AmountBucket = (typeof AMOUNT_BUCKETS)[number];

// Labels and ranges come from the README (Dimension A). Colors are NOT defined here:
// the palette lives in services/map/style/palette.json (single source of truth).
export const AMOUNT_INFO: Record<AmountBucket, { label: string; range: string }> = {
  empty: { label: "Empty", range: "0–10 %" },
  low: { label: "Low", range: "11–40 %" },
  moderate: { label: "Moderate", range: "41–70 %" },
  high: { label: "High", range: "71–90 %" },
  overflow: { label: "Overflow", range: "over 90 %" },
};

export const WASTE_TYPES = [
  "household",
  "plastic",
  "organic",
  "construction",
  "electronic",
  "hazardous",
  "mixed",
  "other",
] as const;
export type WasteType = (typeof WASTE_TYPES)[number];

/** What a user may send. `sensor` exists only on reports from IoT devices. */
export const LOCATION_SOURCES = ["gps", "manual_pin"] as const;
export type LocationSource = (typeof LOCATION_SOURCES)[number];
export type ReportLocationSource = LocationSource | "sensor";

export const REPORT_STATUSES = ["open", "collection_requested", "collected", "invalid"] as const;
export type ReportStatus = (typeof REPORT_STATUSES)[number];

export type ReporterRole = "citizen" | "field_agent" | "supervisor" | "admin" | "sensor";

export const DESCRIPTION_MAX_LENGTH = 500;
export const ACCURACY_MAX_METERS = 10_000;

/**
 * Body of POST /v1/api/locations/reports (ReportCreate).
 * The API rejects unknown fields, and takes the reporter from the JWT: never send ids or reporter data.
 */
export interface ReportCreate {
  latitude: number;
  longitude: number;
  accuracy_m?: number;
  location_source?: LocationSource; // defaults to "gps"
  amount_bucket: AmountBucket;
  waste_type: WasteType;
  description?: string;
  observed_at?: string; // ISO 8601, when the waste was seen; may not be in the future
}

/** Body of PATCH /reports/{id} (ReportUpdate). At least one field; location and reporter cannot change. */
export interface ReportUpdate {
  amount_bucket?: AmountBucket;
  waste_type?: WasteType;
  description?: string;
  status?: ReportStatus;
}

/** A report as returned by the server. */
export interface Report {
  id: string;
  tenant_id: string;
  latitude: number;
  longitude: number;
  accuracy_m: number | null;
  location_source: ReportLocationSource;
  amount_bucket: AmountBucket;
  waste_type: WasteType;
  description: string | null;
  status: ReportStatus;
  reporter: { id: string; role: ReporterRole };
  observed_at: string;
  created_at: string;
  updated_at: string;
  version: number; // same value as the ETag
}

export interface ReportPage {
  items: Report[];
  next_cursor: string | null;
}
