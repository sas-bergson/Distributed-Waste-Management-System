import { test, expect } from '@playwright/test';
import { BUCKETS, FEATURES, ROADS, ROUTES, SELECTORS, STALE_FEATURE } from './contract';
import { mockViewport } from './mocks';

test.describe('Feature 40: markers and legend (palette v2.0.0, #243)', () => {
  test('each bucket has its own colour and shape', async ({ page }) => {
    await mockViewport(page);
    await page.goto(ROUTES.map);

    for (const bucket of BUCKETS) {
      const marker = page.locator(SELECTORS.marker(`loc-${bucket.id}`));
      await expect(marker).toHaveAttribute('data-bucket', bucket.id);
      await expect(marker).toHaveAttribute('data-fill', bucket.fill);
      await expect(marker).toHaveAttribute('data-glyph', bucket.glyph);
    }
  });

  test('a report older than 7 days is shown as unknown', async ({ page }) => {
    await mockViewport(page, { features: [...FEATURES, STALE_FEATURE] });
    await page.goto(ROUTES.map);

    const marker = page.locator(SELECTORS.marker('loc-stale'));
    await expect(marker).toHaveAttribute('data-bucket', 'unknown');
    await expect(marker).toHaveAttribute('data-glyph', 'circle-hollow');
  });

  test('the legend lists every bucket and road condition', async ({ page }) => {
    await mockViewport(page);
    await page.goto(ROUTES.map);

    await expect(page.locator(SELECTORS.legend)).toBeVisible();
    for (const bucket of BUCKETS) {
      const entry = page.locator(SELECTORS.legendBucket(bucket.id));
      await expect(entry).toHaveAttribute('data-fill', bucket.fill);
      await expect(entry).toHaveAttribute('data-glyph', bucket.glyph);
      await expect(entry).toHaveText(/\S/); // a text label, not colour alone
    }
    for (const road of ROADS) {
      const entry = page.locator(SELECTORS.legendRoad(road.id));
      await expect(entry).toHaveAttribute('data-stroke', road.stroke);
      await expect(entry).toHaveAttribute('data-pattern', road.pattern);
      await expect(entry).toHaveText(/\S/);
    }
  });
});
