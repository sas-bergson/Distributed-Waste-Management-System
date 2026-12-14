import { test, expect } from '@playwright/test';
import { API, BUCKETS, ROUTES, SELECTORS, SUMMARY_TENANT_A, TENANT_B } from './contract';
import { mockMe, mockVolumeSummary, recordApiCalls } from './mocks';

test.describe('Feature 42: analytics view (waste volume, #149)', () => {
  test('shows location counts for every palette bucket, the overflow share and data age', async ({
    page,
  }) => {
    await mockMe(page, 'operator');
    await mockVolumeSummary(page);

    await page.goto(ROUTES.analytics);

    await expect(page.locator(SELECTORS.summaryPanel)).toBeVisible();
    for (const bucket of BUCKETS) {
      await expect(page.locator(SELECTORS.bucketCount(bucket))).toContainText(
        String(SUMMARY_TENANT_A.locations.by_bucket[bucket])
      );
    }
    // 0.075 -> "7.5 %" (any locale formatting of 7.5 is accepted).
    await expect(page.locator(SELECTORS.overflowShare)).toContainText(/7[.,]5\s?%/);
    // Figures come from a read model; the page must say how fresh they are.
    await expect(page.locator(SELECTORS.dataAsOf)).toBeVisible();
  });

  test('a non-admin never names a tenant: no tenant_id parameter, no tenant picker', async ({
    page,
  }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, 'operator');
    await mockVolumeSummary(page);

    await page.goto(ROUTES.analytics);
    await expect(page.locator(SELECTORS.summaryPanel)).toBeVisible();

    // #149: `tenant_id` is "Admin only"; other roles get 403 if it differs from their own.
    const calls = api.to(API.volumeSummary, 'GET');
    expect(calls.length).toBeGreaterThan(0);
    for (const call of calls) {
      expect(new URL(call.url()).searchParams.has('tenant_id')).toBe(false);
    }
    await expect(page.locator(SELECTORS.tenantPicker)).toHaveCount(0);
  });

  test('an admin can read another district through the tenant picker (T10)', async ({ page }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, 'admin');
    await mockVolumeSummary(page);

    await page.goto(ROUTES.analytics);
    await page.locator(SELECTORS.tenantPicker).selectOption(TENANT_B);

    await expect
      .poll(() =>
        api
          .to(API.volumeSummary, 'GET')
          .some((c) => new URL(c.url()).searchParams.get('tenant_id') === TENANT_B)
      )
      .toBe(true);
  });

  test('a forbidden role sees a clear message instead of empty charts (403)', async ({ page }) => {
    await mockMe(page, 'field_agent');
    await mockVolumeSummary(page, { status: 403, code: 'FORBIDDEN' });

    await page.goto(ROUTES.analytics);

    await expect(page.locator(SELECTORS.accessDenied)).toBeVisible();
    await expect(page.locator(SELECTORS.summaryPanel)).toHaveCount(0);
  });

  test('a temporary outage (503) offers a retry that loads the figures', async ({ page }) => {
    await mockMe(page, 'operator');
    const summary = await mockVolumeSummary(
      page,
      { status: 503, code: 'SERVICE_UNAVAILABLE' },
      SUMMARY_TENANT_A
    );

    await page.goto(ROUTES.analytics);
    await page.locator(SELECTORS.retryButton).click();

    await expect(page.locator(SELECTORS.summaryPanel)).toBeVisible();
    expect(summary.callCount()).toBeGreaterThanOrEqual(2);
  });
});
