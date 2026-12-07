import type { CreateReportInput, WasteReport } from "../types/report";

export interface ReportApi {
  createReport(input: CreateReportInput): Promise<WasteReport>;
  listReports(): Promise<WasteReport[]>;
  getReport(id: string): Promise<WasteReport>;
  updateReport(id: string, patch: Partial<CreateReportInput>, expectedVersion: number): Promise<WasteReport>;
}

/** status 0 = network unreachable (no HTTP response). The real client must map fetch failures to this. */
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}
