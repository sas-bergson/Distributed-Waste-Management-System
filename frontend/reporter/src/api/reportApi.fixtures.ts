import type { Report } from "../types/report";

// Taken from the example in docs/api/locations.yaml.
export const reportFixtures: Report[] = [
  {
    id: "7f3c2a6e-1b4d-4f7a-9e2a-5c8d1e0b9a11",
    tenant_id: "district-douala-01",
    latitude: 4.0511,
    longitude: 9.7679,
    accuracy_m: 8,
    location_source: "gps",
    amount_bucket: "high",
    waste_type: "household",
    description: "Pile next to the market entrance, blocking the gutter",
    status: "open",
    reporter: { id: "42", role: "field_agent" },
    observed_at: "2026-11-18T08:30:00Z",
    created_at: "2026-11-18T08:30:02Z",
    updated_at: "2026-11-18T08:30:02Z",
    version: 1,
  },
];
