import { test, expect } from '@playwright/test';
import {
  SELECTORS,
  SEED_REQUESTS_DISTRICT_A,
  type SpfStatusEvent,
} from './contract';

test.describe('Feature 41 — Live WebSocket Status, Reconnect Reconciliation & A11y', () => {
  test('propagates ASSIGNED -> IN_PROGRESS -> COLLECTED live without refresh and resets bucket', async ({
    page,
  }) => {
    await page.route('**/api/v1/requests**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: SEED_REQUESTS_DISTRICT_A }),
      });
    });

    let sendWsEvent: ((event: SpfStatusEvent) => void) | undefined;
    await page.routeWebSocket('**/ws**', (ws) => {
      sendWsEvent = (event) => ws.send(JSON.stringify(event));
    });

    await page.goto('/');
    await expect(page.locator(SELECTORS.queueRow('req-101'))).toBeVisible();

    // 1. Transition req-101 to IN_PROGRESS with ETA
    sendWsEvent?.({
      type: 'spf.request.updated',
      payload: {
        ...SEED_REQUESTS_DISTRICT_A[0],
        status: 'IN_PROGRESS',
        assignedProvider: 'HYSACAM-Unit-07',
        etaMinutes: 9,
        updatedAt: '2026-12-07T10:05:00Z',
      },
    });

    await expect(page.locator(SELECTORS.statusBadge('req-101'))).toContainText(
      /IN_PROGRESS/i
    );
    await expect(page.locator(SELECTORS.etaIndicator('req-101'))).toContainText(
      '9'
    );

    // Polite ARIA live region must announce the status transition
    await expect(page.locator(SELECTORS.liveRegion)).toContainText(
      /IN_PROGRESS/i
    );

    // 2. Transition req-101 to COLLECTED -> resets amountBucket to EMPTY/clear
    sendWsEvent?.({
      type: 'spf.request.collected',
      payload: {
        ...SEED_REQUESTS_DISTRICT_A[0],
        status: 'COLLECTED',
        amountBucket: 'EMPTY',
        updatedAt: '2026-12-07T10:20:00Z',
      },
    });

    await expect(page.locator(SELECTORS.statusBadge('req-101'))).toContainText(
      /COLLECTED/i
    );
    await expect(
      page.locator(SELECTORS.mapMarker('loc-overflow-1'))
    ).toHaveAttribute('data-amount-bucket', 'EMPTY');
  });

  test('reconciles missed transitions via REST after WebSocket reconnect', async ({
    page,
  }) => {
    let requestFetchCount = 0;
    await page.route('**/api/v1/requests**', async (route) => {
      requestFetchCount += 1;
      const items =
        requestFetchCount === 1
          ? SEED_REQUESTS_DISTRICT_A
          : [
              {
                ...SEED_REQUESTS_DISTRICT_A[0],
                status: 'COLLECTED',
                amountBucket: 'EMPTY',
                updatedAt: '2026-12-07T10:30:00Z',
              },
              ...SEED_REQUESTS_DISTRICT_A.slice(1),
            ];
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items }),
      });
    });

    let connectionCount = 0;
    await page.routeWebSocket('**/ws**', (ws) => {
      connectionCount += 1;
      if (connectionCount === 1) {
        // Simulate abrupt drop after initial mount
        setTimeout(() => ws.close({ code: 1011, reason: 'Simulated drop' }), 300);
      }
    });

    await page.goto('/');
    await expect(page.locator(SELECTORS.statusBadge('req-101'))).toContainText(
      /REQUESTED/i
    );

    // After automatic reconnect, UI must re-query REST and reconcile req-101 -> COLLECTED
    await expect(page.locator(SELECTORS.statusBadge('req-101'))).toContainText(
      /COLLECTED/i,
      { timeout: 10_000 }
    );
    expect(connectionCount).toBeGreaterThanOrEqual(2);
    expect(requestFetchCount).toBeGreaterThanOrEqual(2);
  });

  test('enforces jurisdiction isolation: ignores events for other districts', async ({
    page,
  }) => {
    await page.route('**/api/v1/requests**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: SEED_REQUESTS_DISTRICT_A }),
      });
    });

    let sendWsEvent: ((event: SpfStatusEvent) => void) | undefined;
    await page.routeWebSocket('**/ws**', (ws) => {
      sendWsEvent = (event) => ws.send(JSON.stringify(event));
    });

    await page.goto('/');
    await expect(page.locator(SELECTORS.queueRows)).toHaveCount(
      SEED_REQUESTS_DISTRICT_A.length
    );

    // Inject an event belonging to another district/tenant
    sendWsEvent?.({
      type: 'spf.request.created',
      payload: {
        id: 'req-foreign-999',
        locationId: 'loc-douala-1',
        districtId: 'district-douala-2',
        zoneLabel: 'Akwa Boulevard',
        amountBucket: 'OVERFLOW',
        status: 'REQUESTED',
        createdAt: '2026-12-07T10:00:00Z',
        updatedAt: '2026-12-07T10:00:00Z',
        coordinates: [9.7, 4.05],
      },
    });

    await expect(page.locator(SELECTORS.queueRow('req-foreign-999'))).toHaveCount(
      0
    );
  });

  test('supports keyboard navigation across filter tabs and queue rows', async ({
    page,
  }) => {
    await page.route('**/api/v1/requests**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: SEED_REQUESTS_DISTRICT_A }),
      });
    });

    await page.goto('/');

    const inProgressTab = page.locator(SELECTORS.filterTab('IN_PROGRESS'));
    await inProgressTab.focus();
    await page.keyboard.press('Enter');
    await expect(page.locator(SELECTORS.queueRows)).toHaveCount(1);

    const row = page.locator(SELECTORS.queueRow('req-103'));
    await row.focus();
    await page.keyboard.press('Enter');
    await expect(page.locator(SELECTORS.locationDrawer)).toBeVisible();
  });
});
