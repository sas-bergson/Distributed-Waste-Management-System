/**
 * Calls the admin pages make. Each one follows a contract that is still in review:
 *
 * - memberships and roles: `.github/doc/api/gateway.yaml` (Feature 16, PR #174), prefix `/v1/api`
 * - districts (tenants): `docs/api/tenants.yaml` v0.2.0 (Feature 15, PR #311), prefix `/v1/api`
 * - waste-volume analytics: `docs/api/analytics.yaml` (Feature 45, PR #149), prefix `/api/v1`
 *
 * The browser never sends `X-Tenant-Id` or `X-User-Id`: the gateway sets them from the token
 * (tenant guard G1, PR #264). The district in a URL always comes from `/me/memberships`.
 */
import { config } from '../../lib/env';
import { mockApi } from './mock';
import type { Membership } from './roles';

export type TenantStatus = 'active' | 'suspended' | 'deleted';

export interface Tenant {
  id: string;
  name: string;
  slug: string;
  status: TenantStatus;
  suspended_reason?: string | null;
  metadata?: Record<string, unknown>;
  created_at: string;
  updated_at?: string;
}

export type BucketCounts = Record<string, number>;

export interface VolumeSummary {
  tenant_id: string;
  from: string;
  to: string;
  data_as_of: string;
  locations: { total: number; by_bucket: BucketCounts };
  reports: { total: number; by_bucket: BucketCounts };
  overflow_share: number;
}

/** A failed call. `status` is 0 when the server could not be reached. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string | null,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const statusOf = (e: unknown): number => (e instanceof ApiError ? e.status : -1);
export const isForbidden = (e: unknown) => statusOf(e) === 403;
export const isUnauthenticated = (e: unknown) => statusOf(e) === 401;

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (init.body !== undefined) headers['Content-Type'] = 'application/json';
  let res: Response;
  try {
    res = await fetch(`${config.apiBase}${path}`, { credentials: 'include', ...init, headers });
  } catch {
    throw new ApiError(0, 'network', 'Network error');
  }
  if (res.status === 204) return undefined as T;
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null; // Not JSON (for example an HTML error page from a proxy).
  }
  if (!res.ok) {
    const error = (body as { error?: { code?: string; message?: string } } | null)?.error;
    throw new ApiError(res.status, error?.code ?? null, error?.message ?? `HTTP ${res.status}`);
  }
  if (body === null || typeof body !== 'object') {
    throw new ApiError(res.status, 'invalid_response', 'The response is not JSON');
  }
  return body as T;
}

/** Follows `next_cursor` (the `{ items, next_cursor }` envelope) up to `maxPages` pages. */
export async function listAll<T>(path: string, maxPages = 20): Promise<T[]> {
  const items: T[] = [];
  let cursor: string | null = null;
  for (let page = 0; page < maxPages; page += 1) {
    const sep = path.includes('?') ? '&' : '?';
    const url: string = cursor ? `${path}${sep}cursor=${encodeURIComponent(cursor)}` : path;
    const body: { items?: T[]; next_cursor?: string | null } = await call(url);
    items.push(...(body.items ?? []));
    cursor = body.next_cursor ?? null;
    if (!cursor) break;
  }
  return items;
}

const seg = encodeURIComponent;
const json = (method: string, body?: unknown): RequestInit =>
  body === undefined ? { method } : { method, body: JSON.stringify(body) };

export const adminApi = {
  /** `GET /v1/api/me/memberships`: the caller's districts and role in each. */
  myMemberships: (): Promise<Membership[]> =>
    config.useMock ? mockApi.myMemberships() : listAll<Membership>('/v1/api/me/memberships'),

  /** `GET /v1/api/tenants/{tenantId}/members`. */
  members: (tenantId: string): Promise<Membership[]> =>
    config.useMock
      ? mockApi.members(tenantId)
      : listAll<Membership>(`/v1/api/tenants/${seg(tenantId)}/members`),

  /** `PATCH /v1/api/tenants/{tenantId}/members/{userId}` with `{ role }` only. */
  setRole: (tenantId: string, userId: string, role: string): Promise<Membership> =>
    config.useMock
      ? mockApi.setRole(tenantId, userId, role)
      : call(`/v1/api/tenants/${seg(tenantId)}/members/${seg(userId)}`, json('PATCH', { role })),

  /** `GET /v1/api/tenants`: all districts for a platform admin, else the caller's own. */
  tenants: (): Promise<Tenant[]> =>
    config.useMock ? mockApi.tenants() : listAll<Tenant>('/v1/api/tenants'),

  /** `PATCH /v1/api/tenants/{id}`: metadata only, never `status`. */
  renameTenant: async (id: string, name: string): Promise<Tenant> =>
    config.useMock
      ? mockApi.renameTenant(id, name)
      : (await call<{ tenant: Tenant }>(`/v1/api/tenants/${seg(id)}`, json('PATCH', { name })))
          .tenant,

  /** `POST /v1/api/tenants/{id}/suspend`, with the optional audit reason. */
  suspendTenant: async (id: string, reason: string): Promise<Tenant> => {
    const body = reason.trim() ? { reason: reason.trim() } : undefined;
    return config.useMock
      ? mockApi.suspendTenant(id, body?.reason ?? null)
      : (await call<{ tenant: Tenant }>(`/v1/api/tenants/${seg(id)}/suspend`, json('POST', body)))
          .tenant;
  },

  /** `POST /v1/api/tenants/{id}/reactivate`. */
  reactivateTenant: async (id: string): Promise<Tenant> =>
    config.useMock
      ? mockApi.reactivateTenant(id)
      : (await call<{ tenant: Tenant }>(`/v1/api/tenants/${seg(id)}/reactivate`, json('POST')))
          .tenant,

  /** `DELETE /v1/api/tenants/{id}`: soft delete of a suspended district. */
  deleteTenant: (id: string): Promise<void> =>
    config.useMock ? mockApi.deleteTenant(id) : call(`/v1/api/tenants/${seg(id)}`, json('DELETE')),

  /**
   * `GET /api/v1/analytics/volume/summary`. `tenantId` is sent only when an admin picks another
   * district; for everyone else the service uses the district in the token.
   */
  volumeSummary: (tenantId?: string): Promise<VolumeSummary> => {
    if (config.useMock) return mockApi.volumeSummary(tenantId);
    const query = tenantId ? `?tenant_id=${seg(tenantId)}` : '';
    return call(`/api/v1/analytics/volume/summary${query}`);
  },
};
