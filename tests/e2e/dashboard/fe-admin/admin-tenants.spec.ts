import { test, expect } from '@playwright/test';
import { API, PLATFORM_ADMIN, ROUTES, SELECTORS, TENANTS, TENANT_A, TENANT_B } from './contract';
import { mockMe, mockTenants, recordApiCalls } from './mocks';

const SUSPENDED_B = TENANTS.map((t) =>
  t.id === TENANT_B ? { ...t, status: 'suspended' as const, suspended_reason: 'Audit' } : t
);

test.describe('Feature 42: tenant management (Feature 15 contract, #311)', () => {
  test('a district admin sees only their own district and no lifecycle actions', async ({
    page,
  }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, 'admin');
    await mockTenants(page, { as: 'admin' });

    await page.goto(ROUTES.tenants);

    await expect(page.locator(SELECTORS.tenantsTable)).toBeVisible();
    await expect(page.locator(SELECTORS.tenantRows)).toHaveCount(1);
    await expect(page.locator(SELECTORS.tenantRow(TENANT_A))).toBeVisible();
    // #311: suspend, reactivate and delete need platform-level admin privileges.
    await expect(page.locator(SELECTORS.tenantSuspend(TENANT_A))).toHaveCount(0);
    await expect(page.locator(SELECTORS.tenantDelete(TENANT_A))).toHaveCount(0);
    expect(api.to(API.tenant(TENANT_B))).toHaveLength(0);
    expect(api.to(API.tenants, 'POST')).toHaveLength(0);
    expect(api.to(API.tenants, 'DELETE')).toHaveLength(0);
  });

  test('a district admin renames their district with a PATCH that never carries status', async ({
    page,
  }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, 'admin');
    const store = await mockTenants(page, { as: 'admin' });

    await page.goto(ROUTES.tenants);
    await page.locator(SELECTORS.tenantEdit(TENANT_A)).click();
    await page.locator(SELECTORS.tenantNameInput).fill('Douala 1 (Akwa)');
    await page.locator(SELECTORS.confirmButton).click();

    await expect(page.locator(SELECTORS.tenantRow(TENANT_A))).toContainText('Douala 1 (Akwa)');
    const patches = api.to(API.tenant(TENANT_A), 'PATCH');
    expect(patches).toHaveLength(1);
    // TenantUpdate is name/slug/metadata only: lifecycle goes through its own endpoints.
    const body = patches[0].postDataJSON() as Record<string, unknown>;
    expect(body).not.toHaveProperty('status');
    expect(body).toMatchObject({ name: 'Douala 1 (Akwa)' });
    expect(store.tenants().find((t) => t.id === TENANT_A)?.status).toBe('active');
  });

  test('a platform admin suspends a district with a reason, then reactivates it', async ({
    page,
  }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, PLATFORM_ADMIN);
    await mockTenants(page, { as: PLATFORM_ADMIN });

    await page.goto(ROUTES.tenants);
    await expect(page.locator(SELECTORS.tenantRows)).toHaveCount(TENANTS.length);

    await page.locator(SELECTORS.tenantSuspend(TENANT_B)).click();
    await page.locator(SELECTORS.suspendReasonInput).fill('Administrative review');
    await page.locator(SELECTORS.confirmButton).click();

    await expect(page.locator(SELECTORS.tenantStatus(TENANT_B))).toContainText(/suspended/i);
    const suspends = api.to(API.suspend(TENANT_B), 'POST');
    expect(suspends).toHaveLength(1);
    expect(suspends[0].postDataJSON()).toEqual({ reason: 'Administrative review' });

    // A suspended district offers reactivate instead of suspend.
    await expect(page.locator(SELECTORS.tenantSuspend(TENANT_B))).toHaveCount(0);
    await page.locator(SELECTORS.tenantReactivate(TENANT_B)).click();

    await expect(page.locator(SELECTORS.tenantStatus(TENANT_B))).toContainText(/active/i);
    expect(api.to(API.reactivate(TENANT_B), 'POST')).toHaveLength(1);
    // Never through PATCH (#311 removed `status` from TenantUpdate).
    expect(api.to(API.tenant(TENANT_B), 'PATCH')).toHaveLength(0);
  });

  test('delete is offered only for a suspended district and asks for confirmation', async ({
    page,
  }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, PLATFORM_ADMIN);
    const store = await mockTenants(page, { as: PLATFORM_ADMIN, initial: SUSPENDED_B });

    await page.goto(ROUTES.tenants);

    // #311: DELETE on an active tenant is a 409, so the page must not offer it.
    await expect(page.locator(SELECTORS.tenantDelete(TENANT_A))).toHaveCount(0);
    await page.locator(SELECTORS.tenantDelete(TENANT_B)).click();
    expect(api.to(API.tenant(TENANT_B), 'DELETE')).toHaveLength(0); // not before confirming
    await page.locator(SELECTORS.confirmButton).click();

    await expect(page.locator(SELECTORS.tenantStatus(TENANT_B))).toContainText(/deleted/i);
    expect(api.to(API.tenant(TENANT_B), 'DELETE')).toHaveLength(1);
    // Soft delete: the id stays known, and nothing more can be done to it.
    expect(store.tenants().find((t) => t.id === TENANT_B)?.status).toBe('deleted');
    await expect(page.locator(SELECTORS.tenantReactivate(TENANT_B))).toHaveCount(0);
    await expect(page.locator(SELECTORS.tenantDelete(TENANT_B))).toHaveCount(0);
  });

  test('a 409 tenant_conflict shows an error and reloads the real status', async ({ page }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, PLATFORM_ADMIN);
    // Another platform admin suspends district B after this page has loaded.
    await mockTenants(page, {
      as: PLATFORM_ADMIN,
      changedElsewhere: { id: TENANT_B, status: 'suspended' },
    });

    await page.goto(ROUTES.tenants);
    await expect(page.locator(SELECTORS.tenantStatus(TENANT_B))).toContainText(/active/i);
    const listsBefore = api.to(API.tenants, 'GET').length;

    await page.locator(SELECTORS.tenantSuspend(TENANT_B)).click();
    await page.locator(SELECTORS.confirmButton).click();

    await expect(page.locator(SELECTORS.errorBanner)).toBeVisible();
    await expect(page.locator(SELECTORS.tenantStatus(TENANT_B))).toContainText(/suspended/i);
    expect(api.to(API.tenants, 'GET').length).toBeGreaterThan(listsBefore);
  });

  test('operators and citizens are shown access denied and no tenant data is requested', async ({
    page,
  }) => {
    for (const role of ['operator', 'citizen'] as const) {
      const api = await recordApiCalls(page);
      await page.unrouteAll({ behavior: 'ignoreErrors' });
      await mockMe(page, role);
      await mockTenants(page, { as: role });

      await page.goto(ROUTES.tenants);

      await expect(page.locator(SELECTORS.accessDenied)).toBeVisible();
      await expect(page.locator(SELECTORS.tenantsTable)).toHaveCount(0);
      expect(api.to(API.tenants)).toHaveLength(0);
    }
  });
});
