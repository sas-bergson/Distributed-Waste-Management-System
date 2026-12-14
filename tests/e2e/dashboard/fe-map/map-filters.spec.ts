import { test, expect } from '@playwright/test';
import { FEATURES, ROUTES, SELECTORS } from './contract';
import { mockViewport } from './mocks';

/**
 * PENDING: the viewport contract (#153) has no filter parameters, so these tests
 * check only what is on screen. They pass whether 40/IMP filters in the browser
 * or in a later server version.
 */
test.describe('Feature 40: filters', () => {
  test.beforeEach(async ({ page }) => {
    await mockViewport(page);
    await page.goto(ROUTES.map);
    await expect(page.locator(SELECTORS.markers)).toHaveCount(FEATURES.length);
  });

  test('unchecking a waste level hides only its markers', async ({ page }) => {
    await page.locator(SELECTORS.bucketFilter('empty')).uncheck();

    await expect(page.locator(SELECTORS.marker('loc-empty'))).toBeHidden();
    await expect(page.locator(SELECTORS.marker('loc-overflow'))).toBeVisible();
  });

  test('unchecking a road condition hides the locations on it', async ({ page }) => {
    await page.locator(SELECTORS.roadFilter('impassable')).uncheck();

    await expect(page.locator(SELECTORS.marker('loc-overflow'))).toBeHidden();
    await expect(page.locator(SELECTORS.marker('loc-high'))).toBeVisible();
  });

  test('clearing the filters brings every marker back', async ({ page }) => {
    await page.locator(SELECTORS.bucketFilter('empty')).uncheck();
    await page.locator(SELECTORS.roadFilter('impassable')).uncheck();

    await page.locator(SELECTORS.clearFilters).click();

    for (const { properties } of FEATURES) {
      await expect(page.locator(SELECTORS.marker(properties.id))).toBeVisible();
    }
  });
});
