import { afterEach, describe, expect, it, vi } from 'vitest';
import { adminApi, ApiError, listAll } from './api';

const ok = (body: unknown, status = 200) => Response.json(body, { status });
const stub = (...answers: Response[]) => {
  const fn = vi.fn();
  answers.forEach((r) => fn.mockResolvedValueOnce(r));
  vi.stubGlobal('fetch', fn);
  return fn;
};
const sent = (fn: ReturnType<typeof vi.fn>, i = 0) =>
  fn.mock.calls[i] as [string, RequestInit & { headers: Record<string, string> }];

afterEach(() => vi.unstubAllGlobals());

describe('admin API client', () => {
  it('follows next_cursor until the last page', async () => {
    const fn = stub(
      ok({ items: [1, 2], next_cursor: 'c2' }),
      ok({ items: [3], next_cursor: null }),
    );
    expect(await listAll<number>('/v1/api/tenants')).toEqual([1, 2, 3]);
    expect(sent(fn, 1)[0]).toBe('/v1/api/tenants?cursor=c2');
  });

  it('changes a role with a PATCH carrying only the role, and no identity headers', async () => {
    const fn = stub(ok({ tenant_id: 't1', user_id: 'u2', role: 'admin', created_at: 'x' }));
    await adminApi.setRole('t1', 'u2', 'admin');
    const [url, init] = sent(fn);
    expect(url).toBe('/v1/api/tenants/t1/members/u2');
    expect(init.method).toBe('PATCH');
    expect(JSON.parse(String(init.body))).toEqual({ role: 'admin' });
    const headers = Object.keys(init.headers).map((h) => h.toLowerCase());
    expect(headers).not.toContain('x-tenant-id');
    expect(headers).not.toContain('x-user-id');
  });

  it('sends no body when a district is suspended without a reason', async () => {
    const fn = stub(ok({ tenant: { id: 't1' } }));
    await adminApi.suspendTenant('t1', '   ');
    expect(sent(fn)[1].body).toBeUndefined();
  });

  it('sends tenant_id to analytics only when a district is picked', async () => {
    const fn = stub(ok({}), ok({}));
    await adminApi.volumeSummary();
    await adminApi.volumeSummary('t 2');
    expect(sent(fn, 0)[0]).toBe('/api/v1/analytics/volume/summary');
    expect(sent(fn, 1)[0]).toBe('/api/v1/analytics/volume/summary?tenant_id=t%202');
  });

  it('turns the error envelope into an ApiError with its code', async () => {
    stub(ok({ error: { code: 'last_admin', message: 'Keep one.', request_id: 'r' } }, 409));
    await expect(adminApi.setRole('t1', 'u1', 'operator')).rejects.toMatchObject({
      status: 409,
      code: 'last_admin',
    });
  });

  it('reports a network failure and a non-JSON answer as errors', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    await expect(adminApi.tenants()).rejects.toMatchObject({ status: 0, code: 'network' });
    stub(new Response('<html></html>', { status: 200 }));
    await expect(adminApi.volumeSummary()).rejects.toBeInstanceOf(ApiError);
  });
});
