import { test, expect } from '@playwright/test';
import { FEATURES, ROUTES, SELECTORS } from './contract';
import { mockViewport } from './mocks';

test.describe('Feature 40: map view (viewport, #153)', () => {
  test('loads one marker for each location in the viewport', async ({ page }) => {
    await mockViewport(page);
    await page.goto(ROUTES.map);

    await expect(page.locator(SELECTORS.map)).toBeVisible();
    await expect(page.locator(SELECTORS.markers)).toHaveCount(FEATURES.length);
  });

  test('asks for a valid bounding box and never names a tenant', async ({ page }) => {
    const api = await mockViewport(page);
    await page.goto(ROUTES.map);
    await expect.poll(() => api.requests.length).toBeGreaterThan(0);

    const request = api.requests[0];
    const query = new URL(request.url()).searchParams;
    for (const name of ['min_lon', 'min_lat', 'max_lon', 'max_lat']) {
      expect(query.has(name), name).toBe(true);
    }
    expect(Number(query.get('min_lon'))).toBeLessThan(Number(query.get('max_lon')));
    expect(Number(query.get('min_lat'))).toBeLessThan(Number(query.get('max_lat')));
    expect(query.has('tenant_id')).toBe(false);
    expect(request.headers()['x-tenant-id']).toBeUndefined();
  });

  test('asks again for the new area after the map is panned', async ({ page }) => {
    const api = await mockViewport(page);
    await page.goto(ROUTES.map);
    await expect(page.locator(SELECTORS.markers)).toHaveCount(FEATURES.length);
    const first = new URL(api.requests[0].url()).search;

    await page.locator(SELECTORS.map).focus();
    await page.keyboard.press('ArrowRight');

    await expect
      .poll(() => new URL(api.requests[api.requests.length - 1].url()).search)
      .not.toBe(first);
  });

  test('selecting a marker opens the location details', async ({ page }) => {
    await mockViewport(page);
    await page.goto(ROUTES.map);

    await page.locator(SELECTORS.marker('loc-overflow')).click();

    await expect(page.locator(SELECTORS.drawer)).toBeVisible();
    await expect(page.locator(SELECTORS.drawer)).toContainText(/overflow/i);
  });

  test('an empty area shows a message, not an error', async ({ page }) => {
    await mockViewport(page, { features: [] });
    await page.goto(ROUTES.map);

    await expect(page.locator(SELECTORS.empty)).toBeVisible();
    await expect(page.locator(SELECTORS.markers)).toHaveCount(0);
    await expect(page.locator(SELECTORS.error)).toBeHidden();
  });

  test('a 503 offers a retry that loads the markers', async ({ page }) => {
    await mockViewport(page, { failFirst: true });
    await page.goto(ROUTES.map);

    await expect(page.locator(SELECTORS.error)).toBeVisible();
    await page.locator(SELECTORS.retry).click();

    await expect(page.locator(SELECTORS.markers)).toHaveCount(FEATURES.length);
  });
});
