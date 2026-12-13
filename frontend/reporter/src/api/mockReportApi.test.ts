import { beforeEach, describe, expect, it } from "vitest";
import type { ReportCreate } from "../types/report";
import { MockReportApi } from "./mockReportApi";

const KEY_A = "01JDEXAMPLE0000000000000A1";
const KEY_B = "01JDEXAMPLE0000000000000B2";

const buildBody = (overrides: Partial<ReportCreate> = {}): ReportCreate => ({
  latitude: 3.848,
  longitude: 11.502,
  amount_bucket: "low",
  waste_type: "plastic",
  ...overrides,
});

describe("MockReportApi", () => {
  let api: MockReportApi;

  beforeEach(() => {
    api = new MockReportApi(0);
  });

  describe("createReport", () => {
    it("returns a Report with the server-side fields", async () => {
      const report = await api.createReport(buildBody(), KEY_A);
      expect(report.id).toBeTruthy();
      expect(report.tenant_id).toBeTruthy();
      expect(report.reporter.id).toBeTruthy();
      expect(report.status).toBe("open");
      expect(report.version).toBe(1);
      expect(report.location_source).toBe("gps"); // default
      expect(report.description).toBeNull();
    });

    it("keeps observed_at when the client sends it, and defaults it otherwise", async () => {
      const sent = await api.createReport(buildBody({ observed_at: "2026-12-01T08:00:00Z" }), KEY_A);
      expect(sent.observed_at).toBe("2026-12-01T08:00:00Z");
      const defaulted = await api.createReport(buildBody(), KEY_B);
      expect(defaulted.observed_at).toBe(defaulted.created_at);
    });

    it("does not create a second report when the same idempotency key is replayed", async () => {
      const first = await api.createReport(buildBody(), KEY_A);
      const replay = await api.createReport(buildBody(), KEY_A);
      expect(replay.id).toBe(first.id);
      const { items } = await api.listReports();
      expect(items.filter((r) => r.id === first.id)).toHaveLength(1);
    });

    it("creates two reports for two different keys", async () => {
      const a = await api.createReport(buildBody(), KEY_A);
      const b = await api.createReport(buildBody(), KEY_B);
      expect(a.id).not.toBe(b.id);
    });

    it("rejects unknown fields such as an id or capturedAt (422)", async () => {
      const body = { ...buildBody(), id: "abc", capturedAt: "2026-12-01T08:00:00Z" } as unknown as ReportCreate;
      await expect(api.createReport(body, KEY_A)).rejects.toMatchObject({
        status: 422,
        errors: expect.arrayContaining([
          expect.objectContaining({ field: "id" }),
          expect.objectContaining({ field: "capturedAt" }),
        ]),
      });
    });

    it("rejects values outside the contract enums (422)", async () => {
      const body = buildBody({ amount_bucket: "HIGH" as never, waste_type: "metal" as never });
      await expect(api.createReport(body, KEY_A)).rejects.toMatchObject({
        status: 422,
        errors: expect.arrayContaining([
          expect.objectContaining({ field: "amount_bucket" }),
          expect.objectContaining({ field: "waste_type" }),
        ]),
      });
    });

    it("rejects coordinates out of range, a too long description and a future observed_at (422)", async () => {
      await expect(api.createReport(buildBody({ latitude: 91 }), KEY_A)).rejects.toMatchObject({ status: 422 });
      await expect(api.createReport(buildBody({ description: "x".repeat(501) }), KEY_A)).rejects.toMatchObject({
        status: 422,
      });
      await expect(
        api.createReport(buildBody({ observed_at: "2999-01-01T00:00:00Z" }), KEY_A),
      ).rejects.toMatchObject({ status: 422 });
    });

    it("accepts manual_pin and a 500 character description", async () => {
      const report = await api.createReport(
        buildBody({ location_source: "manual_pin", description: "x".repeat(500) }),
        KEY_A,
      );
      expect(report.location_source).toBe("manual_pin");
    });

    it("fails with status 0 when a network failure is simulated", async () => {
      api.simulateNetworkFailure = true;
      await expect(api.createReport(buildBody(), KEY_A)).rejects.toMatchObject({ status: 0 });
    });
  });

  describe("listReports / getReport", () => {
    it("filters by amount_bucket and returns a page", async () => {
      await api.createReport(buildBody({ amount_bucket: "overflow" }), KEY_A);
      const page = await api.listReports({ amount_bucket: ["overflow"] });
      expect(page.items).toHaveLength(1);
      expect(page.items[0]?.amount_bucket).toBe("overflow");
      expect(page.next_cursor).toBeNull();
    });

    it("fails with 404 for an unknown report", async () => {
      await expect(api.getReport("does-not-exist")).rejects.toMatchObject({ status: 404 });
    });
  });

  describe("updateReport", () => {
    it("updates a report and increments its version", async () => {
      const created = await api.createReport(buildBody(), KEY_A);
      const updated = await api.updateReport(created.id, { amount_bucket: "high" }, created.version);
      expect(updated.amount_bucket).toBe("high");
      expect(updated.version).toBe(created.version + 1);
    });

    it("rejects an outdated version (412) and an empty patch (422)", async () => {
      const created = await api.createReport(buildBody(), KEY_A);
      await api.updateReport(created.id, { amount_bucket: "high" }, created.version);
      await expect(api.updateReport(created.id, { amount_bucket: "empty" }, created.version)).rejects.toMatchObject({
        status: 412,
      });
      await expect(api.updateReport(created.id, {}, created.version + 1)).rejects.toMatchObject({ status: 422 });
    });
  });
});
