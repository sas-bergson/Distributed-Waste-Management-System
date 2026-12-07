import { ApiError, type ReportApi } from "./reportApi";
import { reportFixtures } from "./reportApi.fixtures";
import type { CreateReportInput, WasteReport } from "../types/report";

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export class MockReportApi implements ReportApi {
  private reports: WasteReport[] = structuredClone(reportFixtures);

  /** Flip to true (see api/index.ts) to test the offline queue. */
  public simulateNetworkFailure = false;

  /** delayMs simulates network latency; tests pass 0. */
  constructor(private readonly delayMs = 400) {}

  private async guard(): Promise<void> {
    await wait(this.delayMs);
    if (this.simulateNetworkFailure) throw new ApiError(0, "Network unreachable");
  }

  private findOrThrow(id: string): WasteReport {
    const found = this.reports.find((r) => r.id === id);
    if (!found) throw new ApiError(404, "Report not found");
    return found;
  }

  // Every method returns copies, like a real server: callers must never hold the stored object.

  async createReport(input: CreateReportInput): Promise<WasteReport> {
    await this.guard();
    const existing = this.reports.find((r) => r.id === input.id);
    if (existing) return { ...existing }; // idempotent: a retried sync must not duplicate
    const { photo, ...rest } = input;
    const report: WasteReport = {
      ...rest,
      reporterId: "user-1",
      tenantId: "district-1",
      version: 1,
      photoUrl: photo ? URL.createObjectURL(photo) : undefined,
    };
    this.reports.push(report);
    return { ...report };
  }

  async listReports(): Promise<WasteReport[]> {
    await this.guard();
    return this.reports.map((r) => ({ ...r }));
  }

  async getReport(id: string): Promise<WasteReport> {
    await this.guard();
    return { ...this.findOrThrow(id) };
  }

  async updateReport(id: string, patch: Partial<CreateReportInput>, expectedVersion: number): Promise<WasteReport> {
    await this.guard();
    const found = this.findOrThrow(id);
    if (found.version !== expectedVersion) throw new ApiError(412, "Version mismatch");
    const fields = { ...patch };
    delete fields.photo; // photos are not patched in the mock
    Object.assign(found, fields, { version: found.version + 1 });
    return { ...found };
  }
}
