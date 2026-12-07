import { test, expect } from '@playwright/test';
import {
  T, AMOUNT_BUCKETS, WASTE_TYPES, ALLOWED_PAYLOAD_KEYS, DESCRIPTION_MAX,
} from './contract';
import { fillReport, mockReportApi, submit } from './helpers';

const optionValues = (page: any, id: string) =>
  page.getByTestId(id).locator('option[value]:not([value=""])')
    .evaluateAll((els: Element[]) => els.map((e) => (e as HTMLOptionElement).value));

test.describe('Report form (online)', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
  });

  test('renders all required fields', async ({ page }) => {
    for (const id of [T.latitude, T.longitude, T.amount, T.wasteType, T.description, T.submit, T.useGps]) {
      await expect(page.getByTestId(id)).toBeVisible();
    }
  });

  test('amount select offers exactly the README buckets', async ({ page }) => {
    expect(await optionValues(page, T.amount)).toEqual([...AMOUNT_BUCKETS]);
  });

  test('waste type select offers exactly the 8 API values', async ({ page }) => {
    expect(await optionValues(page, T.wasteType)).toEqual([...WASTE_TYPES]);
  });

  test('empty submit is blocked and sends nothing', async ({ page }) => {
    const calls = await mockReportApi(page);
    await submit(page);
    await expect(page.getByTestId(T.fieldError).first()).toBeVisible();
    expect(calls).toHaveLength(0);
  });

  for (const [latitude, longitude, field] of [
    ['91', '11.5', 'latitude'], ['-91', '11.5', 'latitude'],
    ['3.8', '181', 'longitude'], ['3.8', '-181', 'longitude'],
    ['abc', '11.5', 'latitude'], ['3.8', '', 'longitude'],
  ] as const) {
    test(`rejects invalid coordinates latitude=${latitude} longitude=${longitude}`, async ({ page }) => {
      const calls = await mockReportApi(page);
      await fillReport(page, { latitude, longitude });
      await submit(page);
      await expect(page.locator(`[data-testid="${T.fieldError}"][data-field="${field}"]`)).toBeVisible();
      expect(calls).toHaveLength(0);
    });
  }

  test('boundary coordinates (90 / 180) are accepted', async ({ page }) => {
    const calls = await mockReportApi(page);
    await fillReport(page, { latitude: '90', longitude: '180' });
    await submit(page);
    await expect.poll(() => calls.length).toBe(1);
  });

  test(`description of ${DESCRIPTION_MAX} chars is accepted`, async ({ page }) => {
    const calls = await mockReportApi(page);
    await fillReport(page, { description: 'a'.repeat(DESCRIPTION_MAX) });
    await submit(page);
    await expect.poll(() => calls.length).toBe(1);
  });

  test(`description of ${DESCRIPTION_MAX + 1} chars is rejected`, async ({ page }) => {
    const calls = await mockReportApi(page);
    await fillReport(page, { description: 'a'.repeat(DESCRIPTION_MAX + 1) });
    await submit(page);
    await expect(page.locator(`[data-testid="${T.fieldError}"][data-field="description"]`)).toBeVisible();
    expect(calls).toHaveLength(0);
  });

  test('GPS button fills coordinates from the device', async ({ page }) => {
    await page.getByTestId(T.useGps).click();
    await expect(page.getByTestId(T.latitude)).toHaveValue(/^3\.848/);
    await expect(page.getByTestId(T.longitude)).toHaveValue(/^11\.502/);
  });

  test('GPS report is sent with location_source "gps" and a numeric accuracy_m', async ({ page }) => {
    const calls = await mockReportApi(page);
    await page.getByTestId(T.useGps).click();
    await page.getByTestId(T.amount).selectOption('high');
    await page.getByTestId(T.wasteType).selectOption('household');
    await submit(page);
    await expect.poll(() => calls.length).toBe(1);
    expect(calls[0].body.location_source).toBe('gps');
    expect(typeof calls[0].body.accuracy_m).toBe('number');
  });

  test('GPS denied falls back to manual pin-drop / manual entry', async ({ browser }) => {
    const ctx = await browser.newContext({ permissions: [] });
    const page = await ctx.newPage();
    await page.goto('/');
    await page.getByTestId(T.useGps).click();
    await expect(page.getByTestId(T.pinDrop)).toBeVisible();
    await expect(page.getByTestId(T.latitude)).toBeEditable();
    await ctx.close();
  });

  test('manually entered location is sent with location_source "manual_pin"', async ({ browser }) => {
    const ctx = await browser.newContext({ permissions: [] });
    const page = await ctx.newPage();
    const calls = await mockReportApi(page);
    await page.goto('/');
    await page.getByTestId(T.useGps).click();
    await fillReport(page);
    await submit(page);
    await expect.poll(() => calls.length).toBe(1);
    expect(calls[0].body.location_source).toBe('manual_pin');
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
      description: 'Overflowing skip near market',
    });
    expect(calls[0].body.latitude).toBeCloseTo(3.848, 4);
    expect(calls[0].body.longitude).toBeCloseTo(11.5021, 4);
    expect(new Date(calls[0].body.observed_at).getTime()).not.toBeNaN(); // ISO timestamp
  });

  test('payload has no keys outside ReportCreate (API rejects unknown fields)', async ({ page }) => {
    const calls = await mockReportApi(page);
    await fillReport(page);
    await submit(page);
    await expect.poll(() => calls.length).toBe(1);
    for (const key of Object.keys(calls[0].body)) {
      expect(ALLOWED_PAYLOAD_KEYS as readonly string[]).toContain(key);
    }
  });

  test('form resets after successful submit', async ({ page }) => {
    await mockReportApi(page, { status: 201 });
    await fillReport(page);
    await submit(page);
    await expect(page.getByTestId(T.toastSuccess)).toBeVisible();
    await expect(page.getByTestId(T.description)).toHaveValue('');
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

  test('description is sent as text, never interpreted as HTML (XSS)', async ({ page }) => {
    const calls = await mockReportApi(page);
    await fillReport(page, { description: '<img src=x onerror=window.__xss=1>' });
    await submit(page);
    await expect.poll(() => calls.length).toBe(1);
    expect(await page.evaluate(() => (window as any).__xss)).toBeUndefined();
  });
});
