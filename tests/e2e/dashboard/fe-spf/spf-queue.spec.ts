import { test, expect } from '@playwright/test';
import {
  API,
  SELECTORS,
  SEED_QUEUE_TENANT_A,
  TENANT_A,
  onPath,
  type CreateRequest,
  type SpfRequest,
} from './contract';
import { mockQueue, mockRealtime } from './mocks';

test.describe('Feature 41: SPF queue hydration, sorting, dispatch, filtering and map sync', () => {
  test.beforeEach(async ({ page }) => {
    await mockQueue(page, () => SEED_QUEUE_TENANT_A);
    await mockRealtime(page);
  });

  test('hydrates the queue on mount, sorted by state, severity and oldest wait time', async ({
    page,
  }) => {
    await page.goto('/');

    await expect(page.locator(SELECTORS.queuePanel)).toBeVisible();
    const rows = page.locator(SELECTORS.queueRows);
    await expect(rows).toHaveCount(SEED_QUEUE_TENANT_A.length);

    // Default order per fe-spf-guide.md:
    // 1. REQUESTED (OVERFLOW before HIGH, oldest wait first)  2. IN_PROGRESS  3. COLLECTED
    const renderedIds = await rows.evaluateAll((els) =>
      els.map((el) => el.getAttribute('data-testid')?.replace('spf-queue-row-', ''))
    );
    expect(renderedIds).toEqual(['req-101', 'req-102', 'req-103', 'req-104']);
  });

  test('dispatches with POST /v1/api/requests and blocks a duplicate while in flight', async ({
    page,
  }) => {
    const newLocationId = 'loc-high-99';
    const posted: CreateRequest[] = [];

    await page.route(onPath(API.requests), async (route) => {
      if (route.request().method() !== 'POST') {
        await route.fallback();
        return;
      }
      posted.push(route.request().postDataJSON() as CreateRequest);
      const created: SpfRequest = {
        id: 'req-999',
        tenant_id: TENANT_A,
        location_id: newLocationId,
        state: 'REQUESTED',
        priority: 'NORMAL',
        notes: null,
        requested_by: 'user-supervisor-a',
        version: 1,
        created_at: '2026-12-07T10:00:00Z',
        updated_at: '2026-12-07T10:00:00Z',
      };
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        headers: { ETag: '"1"', Location: `${API.requests}/req-999` },
        body: JSON.stringify(created),
      });
    });

    await page.goto('/');

    const dispatchBtn = page.locator(SELECTORS.dispatchButton(newLocationId));
    await expect(dispatchBtn).toBeEnabled();
    await dispatchBtn.click();

    // Once an active REQUESTED ticket exists, a second dispatch must be impossible.
    await expect(dispatchBtn).toBeDisabled();
    expect(posted).toHaveLength(1);
    // Body follows `CreateRequest` (#178): the client sends no tenant; it comes from the token.
    expect(posted[0]).toMatchObject({ location_id: newLocationId });
    expect(posted[0]).not.toHaveProperty('tenant_id');

    await expect(page.locator(SELECTORS.queueRow('req-999'))).toBeVisible();
    await expect(page.locator(SELECTORS.statusBadge('req-999'))).toContainText(/REQUESTED/i);
  });

  test('filters by state tabs and by zone search', async ({ page }) => {
    await page.goto('/');

    await page.locator(SELECTORS.filterTab('IN_PROGRESS')).click();
    await expect(page.locator(SELECTORS.queueRows)).toHaveCount(1);
    await expect(page.locator(SELECTORS.queueRow('req-103'))).toBeVisible();

    await page.locator(SELECTORS.filterTab('ALL')).click();
    await page.locator(SELECTORS.searchInput).fill('Bastos');
    await expect(page.locator(SELECTORS.queueRows)).toHaveCount(1);
    await expect(page.locator(SELECTORS.queueRow('req-101'))).toBeVisible();
  });

  test('opens the location detail drawer when a queue row is selected', async ({ page }) => {
    await page.goto('/');

    await page.locator(SELECTORS.queueRow('req-101')).click();

    const drawer = page.locator(SELECTORS.locationDrawer);
    await expect(drawer).toBeVisible();
    await expect(drawer).toContainText('Bastos Rue 1.750');
  });
});
