import { ApiError, type FieldError, type ListReportsQuery, type ReportApi } from "./reportApi";
import { reportFixtures } from "./reportApi.fixtures";
import {
  ACCURACY_MAX_METERS,
  AMOUNT_BUCKETS,
  DESCRIPTION_MAX_LENGTH,
  LOCATION_SOURCES,
  WASTE_TYPES,
  type Report,
  type ReportCreate,
  type ReportPage,
  type ReportUpdate,
} from "../types/report";

const CREATE_KEYS: readonly string[] = [
  "latitude",
  "longitude",
  "accuracy_m",
  "location_source",
  "amount_bucket",
  "waste_type",
  "description",
  "observed_at",
];

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const isNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const inList = (list: readonly string[], v: unknown) => typeof v === "string" && list.includes(v);

/** Mirrors the ReportCreate rules of locations.yaml, so the form is tested against the real contract. */
function validateCreate(body: ReportCreate): FieldError[] {
  const errors: FieldError[] = [];
  const b = body as unknown as Record<string, unknown>;
  const bad = (field: string, message: string) => errors.push({ field, message });

  for (const key of Object.keys(b)) if (!CREATE_KEYS.includes(key)) bad(key, "Unknown field");
  if (!isNumber(b.latitude) || b.latitude < -90 || b.latitude > 90) bad("latitude", "Must be a number from -90 to 90");
  if (!isNumber(b.longitude) || b.longitude < -180 || b.longitude > 180) bad("longitude", "Must be a number from -180 to 180");
  if (b.accuracy_m !== undefined && (!isNumber(b.accuracy_m) || b.accuracy_m < 0 || b.accuracy_m > ACCURACY_MAX_METERS))
    bad("accuracy_m", `Must be a number from 0 to ${ACCURACY_MAX_METERS}`);
  if (b.location_source !== undefined && !inList(LOCATION_SOURCES, b.location_source))
    bad("location_source", "Must be gps or manual_pin");
  if (!inList(AMOUNT_BUCKETS, b.amount_bucket)) bad("amount_bucket", "Not a valid amount bucket");
  if (!inList(WASTE_TYPES, b.waste_type)) bad("waste_type", "Not a valid waste type");
  if (b.description !== undefined && (typeof b.description !== "string" || b.description.length > DESCRIPTION_MAX_LENGTH))
    bad("description", `Must be text of at most ${DESCRIPTION_MAX_LENGTH} characters`);
  if (b.observed_at !== undefined) {
    const t = typeof b.observed_at === "string" ? Date.parse(b.observed_at) : NaN;
    if (Number.isNaN(t)) bad("observed_at", "Must be an ISO 8601 date-time");
    else if (t > Date.now()) bad("observed_at", "May not be in the future");
  }
  return errors;
}

export class MockReportApi implements ReportApi {
  private reports: Report[] = structuredClone(reportFixtures);
  private idByKey = new Map<string, string>(); // idempotency key -> report id

  /** Flip to true (see api/index.ts) to test the offline queue. */
  public simulateNetworkFailure = false;

  /** delayMs simulates network latency; tests pass 0. */
  constructor(private readonly delayMs = 400) {}

  private async guard(): Promise<void> {
    await wait(this.delayMs);
    if (this.simulateNetworkFailure) throw new ApiError(0, "Network unreachable");
  }

  private findOrThrow(id: string): Report {
    const found = this.reports.find((r) => r.id === id);
    if (!found) throw new ApiError(404, "Report not found");
    return found;
  }

  // Every method returns copies, like a real server: callers must never hold the stored object.

  async createReport(body: ReportCreate, idempotencyKey: string): Promise<Report> {
    await this.guard();
    const seenId = this.idByKey.get(idempotencyKey);
    if (seenId) return structuredClone(this.findOrThrow(seenId)); // replay: same report, no duplicate

    const errors = validateCreate(body);
    if (errors.length > 0) throw new ApiError(422, "Validation failed", errors);

    const now = new Date().toISOString();
    const report: Report = {
      id: crypto.randomUUID(),
      tenant_id: "district-douala-01",
      latitude: body.latitude,
      longitude: body.longitude,
      accuracy_m: body.accuracy_m ?? null,
      location_source: body.location_source ?? "gps",
      amount_bucket: body.amount_bucket,
      waste_type: body.waste_type,
      description: body.description ?? null,
      status: "open",
      reporter: { id: "user-1", role: "citizen" },
      observed_at: body.observed_at ?? now,
      created_at: now,
      updated_at: now,
      version: 1,
    };
    this.reports.push(report);
    this.idByKey.set(idempotencyKey, report.id);
    return structuredClone(report);
  }

  async listReports(query: ListReportsQuery = {}): Promise<ReportPage> {
    await this.guard();
    const { amount_bucket, waste_type, status, limit = 100 } = query;
    const items = this.reports
      .filter((r) => !amount_bucket || amount_bucket.includes(r.amount_bucket))
      .filter((r) => !waste_type || waste_type.includes(r.waste_type))
      .filter((r) => !status || status.includes(r.status))
      .sort((a, b) => b.created_at.localeCompare(a.created_at))
      .slice(0, limit)
      .map((r) => structuredClone(r));
    return { items, next_cursor: null };
  }

  async getReport(id: string): Promise<Report> {
    await this.guard();
    return structuredClone(this.findOrThrow(id));
  }

  async updateReport(id: string, patch: ReportUpdate, expectedVersion: number): Promise<Report> {
    await this.guard();
    const found = this.findOrThrow(id);
    if (Object.keys(patch).length === 0) {
      throw new ApiError(422, "Validation failed", [{ field: "body", message: "At least one field is required" }]);
    }
    if (found.version !== expectedVersion) throw new ApiError(412, "Report changed since you read it");
    Object.assign(found, patch, { version: found.version + 1, updated_at: new Date().toISOString() });
    return structuredClone(found);
  }
}
