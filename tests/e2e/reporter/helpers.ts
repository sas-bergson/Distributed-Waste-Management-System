import { Page, BrowserContext, expect } from '@playwright/test';
import { T, REPORT_API, IDB, validReport } from './contract';

export type CapturedRequest = { body: any; headers: Record<string, string> };

/** Mock the report API; records every POST and answers with `status`. */
export async function mockReportApi(
  page: Page,
  opts: { status?: number | ((n: number) => number) } = {},
) {
  const calls: CapturedRequest[] = [];
  await page.route(REPORT_API, async (route) => {
    const req = route.request();
    if (req.method() !== 'POST') return route.fallback();
    calls.push({ body: req.postDataJSON(), headers: req.headers() });
    const s = typeof opts.status === 'function' ? opts.status(calls.length) : opts.status ?? 201;
    await route.fulfill({
      status: s,
      contentType: s < 300 ? 'application/json' : 'application/problem+json',
      body: JSON.stringify(s < 300 ? { id: `srv-${calls.length}` } : { status: s, title: 'mock error' }),
    });
  });
  return calls;
}

export async function fillReport(page: Page, r: Partial<typeof validReport> = {}) {
  const d = { ...validReport, ...r };
  await page.getByTestId(T.latitude).fill(d.latitude);
  await page.getByTestId(T.longitude).fill(d.longitude);
  await page.getByTestId(T.amount).selectOption(d.amount_bucket);
  await page.getByTestId(T.wasteType).selectOption(d.waste_type);
  if (d.description) await page.getByTestId(T.description).fill(d.description);
}

export const submit = (page: Page) => page.getByTestId(T.submit).click();

/** Load the app online first (so assets are cached), then go offline. */
export async function loadThenGoOffline(page: Page, context: BrowserContext) {
  await page.goto('/');
  await expect(page.getByTestId(T.form)).toBeVisible();
  await context.setOffline(true);
}

/** Read raw QueuedReport records straight from IndexedDB. */
export async function readOutbox(page: Page): Promise<any[]> {
  return page.evaluate(
    ({ name, store }) =>
      new Promise<any[]>((resolve, reject) => {
        const open = indexedDB.open(name);
        open.onerror = () => reject(open.error);
        open.onsuccess = () => {
          const tx = open.result.transaction(store, 'readonly');
          const all = tx.objectStore(store).getAll();
          all.onsuccess = () => resolve(all.result);
          all.onerror = () => reject(all.error);
        };
      }),
    IDB,
  );
}
