import type { WasteReport } from "../types/report";

export const reportFixtures: WasteReport[] = [
  {
    id: "00000000-0000-4000-8000-000000000001",
    capturedAt: "2026-12-01T08:30:00Z",
    latitude: 3.848,
    longitude: 11.502,
    locationSource: "GPS",
    accuracyMeters: 12,
    amountBucket: "HIGH",
    wasteType: "household",
    reporterId: "user-1",
    tenantId: "district-1",
    version: 1,
  },
];
