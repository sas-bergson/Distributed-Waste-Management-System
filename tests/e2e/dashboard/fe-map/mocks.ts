/** Network mock for the viewport endpoint of PR #153. */
import type { Page, Request } from '@playwright/test';
import { API, FEATURES, NOW, onPath, type WasteFeature } from './contract';

export interface ViewportMock {
  /** Every viewport request the page sent, in order. */
  requests: Request[];
}

export async function mockViewport(
  page: Page,
  options: { features?: WasteFeature[]; failFirst?: boolean } = {}
): Promise<ViewportMock> {
  const mock: ViewportMock = { requests: [] };
  await page.clock.setFixedTime(NOW);

  await page.route(onPath(API.viewport), async (route) => {
    mock.requests.push(route.request());
    if (options.failFirst && mock.requests.length === 1) {
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'spatial store unavailable' }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/geo+json',
      headers: { 'X-Truncated': 'false' },
      body: JSON.stringify({
        type: 'FeatureCollection',
        features: options.features ?? FEATURES,
      }),
    });
  });

  return mock;
}
