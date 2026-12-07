// Provisional names/values: verify against docs/api/locations.yaml (Feature 18) before the first PR.

export const AMOUNT_BUCKETS = ["EMPTY", "LOW", "MODERATE", "HIGH", "OVERFLOW"] as const;
export type AmountBucket = (typeof AMOUNT_BUCKETS)[number];

// Labels and ranges come from the README (Dimension A). Colors are NOT defined here:
// the palette lives in services/map/style/palette.json (single source of truth).
export const AMOUNT_INFO: Record<AmountBucket, { label: string; range: string }> = {
  EMPTY: { label: "Empty", range: "0–10 %" },
  LOW: { label: "Low", range: "11–40 %" },
  MODERATE: { label: "Moderate", range: "41–70 %" },
  HIGH: { label: "High", range: "71–90 %" },
  OVERFLOW: { label: "Overflow", range: "over 90 %" },
};

// Placeholder list: replace with the values allowed by the API.
export const WASTE_TYPES = ["household", "plastic", "organic", "construction", "hazardous", "other"] as const;
export type WasteType = (typeof WASTE_TYPES)[number];

export type LocationSource = "GPS" | "MANUAL";

/** What the reporter app sends. `id` and `capturedAt` are generated on the device. */
export interface CreateReportInput {
  id: string; // client-generated UUID, makes retries safe (idempotency)
  capturedAt: string; // ISO 8601, time of capture, NOT time of sync
  latitude: number;
  longitude: number;
  accuracyMeters?: number;
  locationSource: LocationSource;
  amountBucket: AmountBucket;
  wasteType: WasteType;
  photo?: Blob;
}

/** What the server returns. */
export interface WasteReport extends Omit<CreateReportInput, "photo"> {
  reporterId: string;
  tenantId: string;
  version: number; // stands in for the ETag
  photoUrl?: string;
}
