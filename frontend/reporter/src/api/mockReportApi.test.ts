import { beforeEach, describe, expect, it } from "vitest";
import type { CreateReportInput } from "../types/report";
import { MockReportApi } from "./mockReportApi";

const buildInput = (overrides: Partial<CreateReportInput> = {}): CreateReportInput => ({
  id: "11111111-1111-4111-8111-111111111111",
  capturedAt: "2026-12-05T10:00:00Z",
  latitude: 3.85,
  longitude: 11.5,
  locationSource: "GPS",
  amountBucket: "LOW",
  wasteType: "plastic",
  ...overrides,
});

describe("MockReportApi", () => {
  let api: MockReportApi;

  beforeEach(() => {
    api = new MockReportApi(0);
  });

  it("creates a report and adds the server-side fields", async () => {
    const report = await api.createReport(buildInput());
    expect(report.reporterId).toBeTruthy();
    expect(report.tenantId).toBeTruthy();
    expect(report.version).toBe(1);
  });

  it("keeps the client-generated id and the capture time", async () => {
    const report = await api.createReport(buildInput());
    expect(report.id).toBe("11111111-1111-4111-8111-111111111111");
    expect(report.capturedAt).toBe("2026-12-05T10:00:00Z");
  });

  it("does not create a duplicate when the same id is sent twice", async () => {
    await api.createReport(buildInput());
    await api.createReport(buildInput());
    const reports = await api.listReports();
    expect(reports.filter((r) => r.id === "11111111-1111-4111-8111-111111111111")).toHaveLength(1);
  });

  it("lists created reports", async () => {
    await api.createReport(buildInput());
    const reports = await api.listReports();
    expect(reports.some((r) => r.id === "11111111-1111-4111-8111-111111111111")).toBe(true);
  });

  it("fails with 404 for an unknown report", async () => {
    await expect(api.getReport("does-not-exist")).rejects.toMatchObject({ status: 404 });
  });

  it("updates a report and increments its version", async () => {
    const created = await api.createReport(buildInput());
    const updated = await api.updateReport(created.id, { amountBucket: "HIGH" }, created.version);
    expect(updated.amountBucket).toBe("HIGH");
    expect(updated.version).toBe(created.version + 1);
  });

  it("rejects an update made with an outdated version (412)", async () => {
    const created = await api.createReport(buildInput());
    await api.updateReport(created.id, { amountBucket: "HIGH" }, created.version);
    await expect(api.updateReport(created.id, { amountBucket: "EMPTY" }, created.version)).rejects.toMatchObject({
      status: 412,
    });
  });

  it("fails with status 0 when a network failure is simulated", async () => {
    api.simulateNetworkFailure = true;
    await expect(api.createReport(buildInput())).rejects.toMatchObject({ status: 0 });
  });
});
