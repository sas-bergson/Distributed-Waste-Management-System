import { test, expect } from '@playwright/test';
import {
  SELECTORS,
  SEED_REQUESTS_DISTRICT_A,
  type SpfRequestItem,
} from './contract';

test.describe('Feature 41 — SPF Queue Hydration, Sorting, Filtering & Map Sync', () => {
  test.beforeEach(async ({ page }) => {
    await page.route('**/api/v1/requests**', async (route) => {
      if (route.request().method() === 'GET') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ items: SEED_REQUESTS_DISTRICT_A }),
        });
        return;
      }
      await route.continue();
    });
  });

  test('hydrates active SPF queue on mount sorted by status, severity, and oldest wait time', async ({
    page,
  }) => {
    await page.goto('/');

    const panel = page.locator(SELECTORS.queuePanel);
    await expect(panel).toBeVisible();

    const rows = page.locator(SELECTORS.queueRows);
    await expect(rows).toHaveCount(SEED_REQUESTS_DISTRICT_A.length);

    // Default sort order per fe-spf-guide.md:
    // 1. REQUESTED (OVERFLOW before HIGH, oldest wait time first)
    // 2. IN_PROGRESS
    // 3. COLLECTED
    const renderedIds = await rows.evaluateAll((els) =>
      els.map((el) => el.getAttribute('data-testid')?.replace('spf-queue-row-', ''))
    );
    expect(renderedIds).toEqual(['req-101', 'req-102', 'req-103', 'req-104']);
  });

  test('dispatches a new SPF request and prevents duplicate submission while in flight', async ({
    page,
  }) => {
    const newLocationId = 'loc-high-99';
    let postCount = 0;

    await page.route('**/api/v1/requests', async (route) => {
      if (route.request().method() === 'POST') {
        postCount += 1;
        const created: SpfRequestItem = {
          id: 'req-999',
          locationId: newLocationId,
          districtId: 'district-yaounde-1',
          zoneLabel: 'Mvog-Mbi',
          amountBucket: 'HIGH',
          status: 'REQUESTED',
          createdAt: '2026-12-07T10:00:00Z',
          updatedAt: '2026-12-07T10:00:00Z',
          coordinates: [11.519, 3.852],
        };
        await route.fulfill({
          status: 201,
          contentType: 'application/json',
          body: JSON.stringify(created),
        });
        return;
      }
      await route.continue();
    });

    await page.goto('/');

    const dispatchBtn = page.locator(SELECTORS.dispatchButton(newLocationId));
    await expect(dispatchBtn).toBeEnabled();
    await dispatchBtn.click();

    // Button must disable once an open REQUESTED ticket exists (no duplicate dispatches)
    await expect(dispatchBtn).toBeDisabled();
    expect(postCount).toBe(1);

    await expect(page.locator(SELECTORS.queueRow('req-999'))).toBeVisible();
    await expect(page.locator(SELECTORS.statusBadge('req-999'))).toContainText(
      /REQUESTED/i
    );
  });

  test('filters queue by status tabs and district/zone search without dropping WS', async ({
    page,
  }) => {
    await page.goto('/');

    // Filter to IN_PROGRESS
    await page.locator(SELECTORS.filterTab('IN_PROGRESS')).click();
    await expect(page.locator(SELECTORS.queueRows)).toHaveCount(1);
    await expect(page.locator(SELECTORS.queueRow('req-103'))).toBeVisible();

    // Filter back to ALL and search by zone label
    await page.locator(SELECTORS.filterTab('ALL')).click();
    await page.locator(SELECTORS.searchInput).fill('Bastos');
    await expect(page.locator(SELECTORS.queueRows)).toHaveCount(1);
    await expect(page.locator(SELECTORS.queueRow('req-101'))).toBeVisible();
  });

  test('synchronizes queue row selection with map detail drawer', async ({
    page,
  }) => {
    await page.goto('/');

    await page.locator(SELECTORS.queueRow('req-101')).click();

    const drawer = page.locator(SELECTORS.locationDrawer);
    await expect(drawer).toBeVisible();
    await expect(drawer).toContainText('Bastos Rue 1.750');
  });
});
