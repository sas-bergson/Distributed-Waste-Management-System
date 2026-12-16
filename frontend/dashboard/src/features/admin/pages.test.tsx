import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AnalyticsPage } from './AnalyticsPage';
import { MembersPage } from './MembersPage';
import { TenantsPage } from './TenantsPage';

const T1 = 'tenant-1';
const me = (role: string) => ({
  tenant_id: T1,
  user_id: 'u1',
  role,
  created_at: '2026-12-01T08:00:00Z',
});
const members = [me('admin'), { ...me('operator'), user_id: 'u2' }];
const json = (body: unknown, status = 200) => Response.json(body, { status });

/** Answers by method and path; records every call. */
function serve(routes: Record<string, (init: RequestInit) => Response>) {
  const calls: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const key = `${init.method ?? 'GET'} ${url}`;
      calls.push(key);
      const answer = routes[key];
      return answer ? answer(init) : json({ error: { code: 'not_found' } }, 404);
    }),
  );
  return calls;
}

function show(page: ReactNode) {
  const client = new QueryClient();
  render(<QueryClientProvider client={client}>{page}</QueryClientProvider>);
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('MembersPage', () => {
  it('shows the last-admin refusal and keeps the role', async () => {
    serve({
      'GET /v1/api/me/memberships': () => json({ items: [me('admin')] }),
      [`GET /v1/api/tenants/${T1}/members`]: () => json({ items: members }),
      [`PATCH /v1/api/tenants/${T1}/members/u1`]: () =>
        json({ error: { code: 'last_admin', message: 'x', request_id: 'r' } }, 409),
    });
    show(<MembersPage />);
    const select = await screen.findByTestId('admin-member-role-select-u1');
    await userEvent.selectOptions(select, 'operator');
    expect((await screen.findByTestId('admin-error')).textContent).toMatch(/at least one admin/i);
    expect(screen.getByTestId('admin-member-role-u1').textContent).toMatch('admin');
  });

  it('gives an operator a read-only list', async () => {
    serve({
      'GET /v1/api/me/memberships': () => json({ items: [me('operator')] }),
      [`GET /v1/api/tenants/${T1}/members`]: () => json({ items: members }),
    });
    show(<MembersPage />);
    expect(await screen.findByTestId('admin-member-row-u2')).toBeTruthy();
    expect(screen.queryByTestId('admin-member-role-select-u2')).toBeNull();
  });

  it('denies a citizen without asking for the members', async () => {
    const calls = serve({ 'GET /v1/api/me/memberships': () => json({ items: [me('citizen')] }) });
    show(<MembersPage />);
    expect(await screen.findByTestId('admin-access-denied')).toBeTruthy();
    expect(calls).toEqual(['GET /v1/api/me/memberships']);
  });
});

describe('TenantsPage', () => {
  it('lets a district admin rename their district but offers no lifecycle action', async () => {
    let body: unknown;
    serve({
      'GET /v1/api/me/memberships': () => json({ items: [me('admin')] }),
      'GET /v1/api/tenants': () =>
        json({
          items: [{ id: T1, name: 'Douala 1', slug: 'd1', status: 'active', created_at: 'x' }],
        }),
      [`PATCH /v1/api/tenants/${T1}`]: (init) => {
        body = JSON.parse(String(init.body));
        return json({
          tenant: { id: T1, name: 'Akwa', slug: 'd1', status: 'active', created_at: 'x' },
        });
      },
    });
    show(<TenantsPage />);
    await userEvent.click(await screen.findByTestId(`admin-tenant-edit-${T1}`));
    expect(screen.queryByTestId(`admin-tenant-suspend-${T1}`)).toBeNull();
    const input = screen.getByTestId('admin-tenant-name-input');
    await userEvent.clear(input);
    await userEvent.type(input, 'Akwa');
    await userEvent.click(screen.getByTestId('admin-confirm'));
    await waitFor(() =>
      expect(screen.getByTestId(`admin-tenant-row-${T1}`).textContent).toMatch('Akwa'),
    );
    expect(body).toEqual({ name: 'Akwa' });
  });
});

describe('AnalyticsPage', () => {
  it('shows the counts, the overflow share and the data age', async () => {
    serve({
      'GET /v1/api/me/memberships': () => json({ items: [me('operator')] }),
      'GET /api/v1/analytics/volume/summary': () =>
        json({
          tenant_id: T1,
          from: '2026-11-01T00:00:00Z',
          to: '2026-12-01T00:00:00Z',
          data_as_of: '2026-11-30T23:58:12Z',
          locations: {
            total: 10,
            by_bucket: { empty: 1, low: 2, moderate: 3, high: 2, overflow: 1, unknown: 1 },
          },
          reports: { total: 4, by_bucket: { empty: 1, low: 1, moderate: 1, high: 1, overflow: 0 } },
          overflow_share: 0.1,
        }),
    });
    show(<AnalyticsPage />);
    expect((await screen.findByTestId('analytics-locations-moderate')).textContent).toMatch('3');
    expect(screen.getByTestId('analytics-overflow-share').textContent).toMatch('10%');
    expect(screen.getByTestId('analytics-data-as-of')).toBeTruthy();
    expect(screen.queryByTestId('analytics-tenant-picker')).toBeNull();
  });

  it('shows access denied on 403', async () => {
    serve({
      'GET /v1/api/me/memberships': () => json({ items: [me('operator')] }),
      'GET /api/v1/analytics/volume/summary': () =>
        json({ error: { code: 'FORBIDDEN', message: 'no', request_id: 'r' } }, 403),
    });
    show(<AnalyticsPage />);
    expect(await screen.findByTestId('admin-access-denied')).toBeTruthy();
  });
});
