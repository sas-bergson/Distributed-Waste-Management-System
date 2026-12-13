import type { AmountBucket, Report, ReportCreate, ReportPage, ReportStatus, ReportUpdate, WasteType } from "../types/report";

/** Filters of GET /reports. bbox, updated_since and cursor are added with the HTTP client. */
export interface ListReportsQuery {
  amount_bucket?: AmountBucket[];
  waste_type?: WasteType[];
  status?: ReportStatus[];
  limit?: number; // 1..500, default 100
}

export interface ReportApi {
  /**
   * `idempotencyKey` is the queue item's local_id (ULID). The HTTP client sends it as the
   * `X-Idempotency-Key` header, never in the body. Sending the same key twice must not create two reports.
   */
  createReport(body: ReportCreate, idempotencyKey: string): Promise<Report>;
  listReports(query?: ListReportsQuery): Promise<ReportPage>;
  getReport(id: string): Promise<Report>;
  /** `expectedVersion` is the report's `version` (the ETag); the HTTP client sends it as `If-Match`. */
  updateReport(id: string, patch: ReportUpdate, expectedVersion: number): Promise<Report>;
}

export interface FieldError {
  field: string;
  message: string;
}

/** status 0 = network unreachable (no HTTP response). The real client must map fetch failures to this. */
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public errors: FieldError[] = [],
  ) {
    super(message);
    this.name = "ApiError";
  }
}
