import { test, expect } from '@playwright/test';
import { API, MEMBERS_TENANT_A, ROUTES, SELECTORS, TENANT_A, TENANT_B } from './contract';
import { mockMe, mockMembers, recordApiCalls } from './mocks';

const OPERATOR = MEMBERS_TENANT_A[1];
const ADMIN_ME = MEMBERS_TENANT_A[0];

test.describe('Feature 42: tenant members administration (RBAC, #174)', () => {
  test('an admin sees the members of their own tenant only', async ({ page }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, 'admin');
    await mockMembers(page);

    await page.goto(ROUTES.members);

    await expect(page.locator(SELECTORS.membersTable)).toBeVisible();
    await expect(page.locator(SELECTORS.memberRows)).toHaveCount(MEMBERS_TENANT_A.length);

    // The tenant in the URL comes from /me/memberships, never from a choice in the page (G1).
    expect(api.to(API.members(TENANT_A), 'GET').length).toBeGreaterThan(0);
    expect(api.to(`/v1/api/tenants/${TENANT_B}`)).toHaveLength(0);
    // Identity headers are set by the gateway only (#174: "Clients must never send these").
    for (const call of api.calls) {
      expect(call.headers()['x-tenant-id']).toBeUndefined();
      expect(call.headers()['x-user-id']).toBeUndefined();
    }
  });

  test('an admin changes a member role with a PATCH carrying only the role', async ({ page }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, 'admin');
    const store = await mockMembers(page);

    await page.goto(ROUTES.members);
    await page.locator(SELECTORS.roleSelect(OPERATOR.user_id)).selectOption('admin');

    await expect(page.locator(SELECTORS.memberRole(OPERATOR.user_id))).toContainText('admin');
    const patches = api.to(API.member(TENANT_A, OPERATOR.user_id), 'PATCH');
    expect(patches).toHaveLength(1);
    // MembershipUpdate is `additionalProperties: false` with `role` only.
    expect(patches[0].postDataJSON()).toEqual({ role: 'admin' });
    expect(store.members().find((m) => m.user_id === OPERATOR.user_id)?.role).toBe('admin');
  });

  test('demoting the last admin is refused (409) and the role stays unchanged', async ({
    page,
  }) => {
    await mockMe(page, 'admin');
    await mockMembers(page);

    await page.goto(ROUTES.members);
    await page.locator(SELECTORS.roleSelect(ADMIN_ME.user_id)).selectOption('operator');

    await expect(page.locator(SELECTORS.errorBanner)).toContainText(/at least one admin/i);
    await expect(page.locator(SELECTORS.memberRole(ADMIN_ME.user_id))).toContainText('admin');
  });

  test('a non-admin member sees the list read-only and never sends a change', async ({
    page,
  }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, 'operator');
    await mockMembers(page);

    await page.goto(ROUTES.members);

    // #174: "List and read memberships: any member of the tenant."
    await expect(page.locator(SELECTORS.memberRows)).toHaveCount(MEMBERS_TENANT_A.length);
    // "Add, change, or remove members: admin of that tenant."
    await expect(page.locator(SELECTORS.roleSelect(OPERATOR.user_id))).toHaveCount(0);
    expect(api.to('/v1/api/tenants/', 'PATCH')).toHaveLength(0);
    expect(api.to('/v1/api/tenants/', 'POST')).toHaveLength(0);
    expect(api.to('/v1/api/tenants/', 'DELETE')).toHaveLength(0);
  });

  test('a citizen is shown access denied and no member data is requested', async ({ page }) => {
    const api = await recordApiCalls(page);
    await mockMe(page, 'citizen');
    await mockMembers(page);

    await page.goto(ROUTES.members);

    await expect(page.locator(SELECTORS.accessDenied)).toBeVisible();
    await expect(page.locator(SELECTORS.membersTable)).toHaveCount(0);
    expect(api.to('/v1/api/tenants/')).toHaveLength(0);
  });
});
