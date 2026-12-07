import { MockReportApi } from "./mockReportApi";
import type { ReportApi } from "./reportApi";

const mock = new MockReportApi();

// Later: import.meta.env.VITE_API_MODE === "http" ? new HttpReportApi() : mock
export const reportApi: ReportApi = mock;

// Dev only: in the browser console run  __mockReportApi.simulateNetworkFailure = true
if (import.meta.env.DEV) {
  (window as unknown as { __mockReportApi: MockReportApi }).__mockReportApi = mock;
}
