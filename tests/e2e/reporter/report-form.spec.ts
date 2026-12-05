import { test, expect } from '@playwright/test';
import { T, AMOUNT_BUCKETS, WASTE_TYPES } from './contract';
import { fillReport, mockReportApi, submit } from './helpers';

test.describe('Report form (online)', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
  });

  test('renders all required fields', async ({ page }) => {
    for (const id of [T.lat, T.lon, T.amount, T.wasteType, T.submit, T.useGps]) {
      await expect(page.getByTestId(id)).toBeVisible();
    }
  });

  test('amount select offers exactly the README buckets', async ({ page }) => {
    const opts = await page.getByTestId(T.amount).locator('option[value]:not([value=""])').evaluateAll(
      (els) => els.map((e) => (e as HTMLOptionElement).value),
    );
    expect(opts).toEqual([...AMOUNT_BUCKETS]);
  });

  test('waste type select offers the agreed types', async ({ page }) => {
    const opts = await page.getByTestId(T.wasteType).locator('option[value]:not([value=""])').evaluateAll(
      (els) => els.map((e) => (e as HTMLOptionElement).value),
    );
    expect(opts).toEqual([...WASTE_TYPES]);
  });

  test('empty submit is blocked and sends nothing', async ({ page }) => {
    const calls = await mockReportApi(page);
    await submit(page);
    await expect(page.getByTestId(T.fieldError).first()).toBeVisible();
    expect(calls).toHaveLength(0);
  });

  for (const [lat, lon, field] of [
    ['91', '11.5', 'lat'], ['-91', '11.5', 'lat'],
    ['3.8', '181', 'lon'], ['3.8', '-181', 'lon'],
    ['abc', '11.5', 'lat'], ['3.8', '', 'lon'],
  ] as const) {
    test(`rejects invalid coordinates lat=${lat} lon=${lon}`, async ({ page }) => {
      const calls = await mockReportApi(page);
      await fillReport(page, { lat, lon });
      await submit(page);
      await expect(page.locator(`[data-testid="${T.fieldError}"][data-field="${field}"]`)).toBeVisible();
      expect(calls).toHaveLength(0);
    });
  }

  test('boundary coordinates (90 / 180) are accepted', async ({ page }) => {
    const calls = await mockReportApi(page);
    await fillReport(page, { lat: '90', lon: '180' });
    await submit(page);
    await expect.poll(() => calls.length).toBe(1);
  });

  test('GPS button fills coordinates from the device', async ({ page }) => {
    await page.getByTestId(T.useGps).click();
    await expect(page.getByTestId(T.lat)).toHaveValue(/^3\.848/);
    await expect(page.getByTestId(T.lon)).toHaveValue(/^11\.502/);
  });

  test('GPS denied falls back to manual pin-drop / manual entry', async ({ browser }) => {
    const ctx = await browser.newContext({ permissions: [] });
    const page = await ctx.newPage();
    await page.goto('/');
    await page.getByTestId(T.useGps).click();
    await expect(page.getByTestId(T.pinDrop)).toBeVisible();
    await expect(page.getByTestId(T.lat)).toBeEditable();
    await ctx.close();
  });

  test('valid submit POSTs the expected payload and confirms', async ({ page }) => {
    const calls = await mockReportApi(page, { status: 201 });
    await fillReport(page);
    await submit(page);
    await expect(page.getByTestId(T.toastSuccess)).toBeVisible();
    expect(calls).toHaveLength(1);
    expect(calls[0].body).toMatchObject({
      amount_bucket: 'high',
      waste_type: 'household',
      notes: 'Overflowing skip near market',
    });
    expect(calls[0].body.lat).toBeCloseTo(3.848, 4);
    expect(calls[0].body.lon).toBeCloseTo(11.5021, 4);
    expect(new Date(calls[0].body.captured_at).getTime()).not.toBeNaN(); // ISO timestamp
  });

  test('form resets after successful submit', async ({ page }) => {
    await mockReportApi(page, { status: 201 });
    await fillReport(page);
    await submit(page);
    await expect(page.getByTestId(T.toastSuccess)).toBeVisible();
    await expect(page.getByTestId(T.notes)).toHaveValue('');
  });

  test('server 422 shows an error and does NOT queue the report', async ({ page }) => {
    await mockReportApi(page, { status: 422 });
    await fillReport(page);
    await submit(page);
    await expect(page.getByTestId(T.fieldError).first()).toBeVisible();
    await expect(page.getByTestId(T.queueCount)).toHaveText('0');
  });

  test('double-click on submit sends only one request', async ({ page }) => {
    const calls = await mockReportApi(page);
    await fillReport(page);
    await page.getByTestId(T.submit).dblclick();
    await page.waitForTimeout(500);
    expect(calls).toHaveLength(1);
  });

  test('notes are sent as text, never interpreted as HTML (XSS)', async ({ page }) => {
    const calls = await mockReportApi(page);
    await fillReport(page, { notes: '<img src=x onerror=window.__xss=1>' });
    await submit(page);
    await expect.poll(() => calls.length).toBe(1);
    expect(await page.evaluate(() => (window as any).__xss)).toBeUndefined();
  });
});
