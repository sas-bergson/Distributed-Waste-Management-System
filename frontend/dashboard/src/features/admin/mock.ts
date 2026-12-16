/**
 * Fixture back end for `pnpm dev:mock`: the admin pages work with no gateway running, as the
 * lecturer asked in #111 ("build your own lab and mock environment"). It follows the same
 * contracts and rules as the real services (last-admin rule, tenant lifecycle, 409 conflicts).
 *
 * The signed-in role is chosen with `?role=` in the address, for example
 * `/admin/members?role=operator`. The default is `platform_admin`, which sees everything.
 * All names and ids are fictional.
 */
import type { Membership } from './roles';
import type { Tenant, VolumeSummary } from './api';
import { ApiError } from './api';
import { KNOWN_DISTRICTS } from './districts';

const ME = '33333333-cccc-4ccc-8ccc-000000000001';
const [A, B] = KNOWN_DISTRICTS;

const tenants: Tenant[] = KNOWN_DISTRICTS.map((d, i) => ({
  id: d.id,
  name: d.name,
  slug: d.name.toLowerCase().replace(/\s+/g, '-'),
  status: 'active',
  suspended_reason: null,
  created_at: `2026-11-2${i}T08:00:00Z`,
}));

let members: Membership[] = [
  { tenant_id: A!.id, user_id: ME, role: 'admin', created_at: '2026-12-01T08:00:00Z' },
  {
    tenant_id: A!.id,
    user_id: '33333333-cccc-4ccc-8ccc-000000000002',
    role: 'operator',
    created_at: '2026-12-02T08:00:00Z',
  },
  {
    tenant_id: A!.id,
    user_id: '33333333-cccc-4ccc-8ccc-000000000003',
    role: 'field_agent',
    created_at: '2026-12-03T08:00:00Z',
  },
  {
    tenant_id: B!.id,
    user_id: '33333333-cccc-4ccc-8ccc-000000000004',
    role: 'admin',
    created_at: '2026-12-04T08:00:00Z',
  },
];

function role(): string {
  const asked = new URLSearchParams(globalThis.location?.search ?? '').get('role');
  return asked || 'platform_admin';
}

const wait = <T>(value: T): Promise<T> =>
  new Promise((resolve) => setTimeout(() => resolve(structuredClone(value)), 150));
const fail = (status: number, code: string, message: string) =>
  Promise.reject(new ApiError(status, code, message));
const find = (id: string) => tenants.find((t) => t.id === id);

export const mockApi = {
  myMemberships: () =>
    wait([{ tenant_id: A!.id, user_id: ME, role: role(), created_at: '2026-12-01T08:00:00Z' }]),

  members: (tenantId: string) => wait(members.filter((m) => m.tenant_id === tenantId)),

  setRole: (tenantId: string, userId: string, next: string) => {
    const own = members.filter((m) => m.tenant_id === tenantId);
    const target = own.find((m) => m.user_id === userId);
    if (!target) return fail(404, 'not_found', 'Resource not found.');
    const admins = own.filter((m) => m.role === 'admin').length;
    if (target.role === 'admin' && next !== 'admin' && admins === 1) {
      return fail(409, 'last_admin', 'A tenant must always keep at least one admin.');
    }
    members = members.map((m) => (m === target ? { ...m, role: next } : m));
    return wait({ ...target, role: next });
  },

  tenants: () =>
    wait(role() === 'platform_admin' ? tenants : tenants.filter((t) => t.id === A!.id)),

  renameTenant: (id: string, name: string) => {
    const t = find(id);
    if (!t) return fail(404, 'tenant_not_found', 'Tenant not found.');
    t.name = name;
    return wait(t);
  },

  suspendTenant: (id: string, reason: string | null) => {
    const t = find(id);
    if (!t) return fail(404, 'tenant_not_found', 'Tenant not found.');
    if (t.status !== 'active')
      return fail(409, 'tenant_conflict', `Tenant is already ${t.status}.`);
    Object.assign(t, { status: 'suspended', suspended_reason: reason });
    return wait(t);
  },

  reactivateTenant: (id: string) => {
    const t = find(id);
    if (!t) return fail(404, 'tenant_not_found', 'Tenant not found.');
    if (t.status !== 'suspended') {
      return fail(409, 'tenant_conflict', `Tenant is already ${t.status}.`);
    }
    Object.assign(t, { status: 'active', suspended_reason: null });
    return wait(t);
  },

  deleteTenant: async (id: string) => {
    const t = find(id);
    if (!t) return fail(404, 'tenant_not_found', 'Tenant not found.');
    if (t.status !== 'suspended') {
      return fail(409, 'tenant_conflict', `Tenant is already ${t.status}.`);
    }
    t.status = 'deleted';
    await wait(null);
  },

  volumeSummary: (tenantId?: string): Promise<VolumeSummary> => {
    if (!['platform_admin', 'admin', 'operator', 'supervisor'].includes(role())) {
      return fail(403, 'FORBIDDEN', 'Insufficient role.');
    }
    const other = tenantId && tenantId !== A!.id;
    return wait({
      tenant_id: tenantId ?? A!.id,
      from: '2026-11-01T00:00:00Z',
      to: '2026-12-01T00:00:00Z',
      data_as_of: '2026-11-30T23:58:12Z',
      locations: {
        total: other ? 236 : 412,
        by_bucket: other
          ? { empty: 41, low: 70, moderate: 62, high: 37, overflow: 12, unknown: 14 }
          : { empty: 60, low: 98, moderate: 121, high: 84, overflow: 31, unknown: 18 },
      },
      reports: {
        total: other ? 802 : 1530,
        by_bucket: other
          ? { empty: 150, low: 260, moderate: 230, high: 120, overflow: 42 }
          : { empty: 210, low: 402, moderate: 488, high: 301, overflow: 129 },
      },
      overflow_share: other ? 0.051 : 0.075,
    });
  },
};
