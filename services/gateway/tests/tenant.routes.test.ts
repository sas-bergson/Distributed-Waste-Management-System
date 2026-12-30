import { describe, it, expect, beforeEach } from 'vitest';
import { buildApp } from '../src/app.js';
import {
  InMemoryTenantRepository,
  TenantService,
} from '../src/services/tenant.service.js';

describe('Tenant CRUD routes (/v1/api/tenants)', () => {
  let tenantService: TenantService;

  beforeEach(() => {
    tenantService = new TenantService(new InMemoryTenantRepository());
  });

  it('creates, fetches, lists, suspends, and soft-deletes a tenant', async () => {
    const app = await buildApp({ tenantService });

    // POST create
    const createRes = await app.inject({
      method: 'POST',
      url: '/v1/api/tenants',
      payload: { name: 'Yaounde Central', slug: 'yaounde-central' },
    });
    expect(createRes.statusCode).toBe(201);
    const created = createRes.json().data;
    expect(created.slug).toBe('yaounde-central');
    expect(created.status).toBe('active');

    // GET by id
    const getRes = await app.inject({
      method: 'GET',
      url: `/v1/api/tenants/${created.id}`,
    });
    expect(getRes.statusCode).toBe(200);
    expect(getRes.json().data.id).toBe(created.id);

    // GET list
    const listRes = await app.inject({
      method: 'GET',
      url: '/v1/api/tenants',
    });
    expect(listRes.statusCode).toBe(200);
    expect(listRes.json().data).toHaveLength(1);

    // DELETE while active -> 409
    const earlyDeleteRes = await app.inject({
      method: 'DELETE',
      url: `/v1/api/tenants/${created.id}`,
    });
    expect(earlyDeleteRes.statusCode).toBe(409);
    expect(earlyDeleteRes.json().error.code).toBe('TENANT_MUST_BE_SUSPENDED');

    // PATCH suspend
    const suspendRes = await app.inject({
      method: 'PATCH',
      url: `/v1/api/tenants/${created.id}`,
      payload: { status: 'suspended' },
    });
    expect(suspendRes.statusCode).toBe(200);
    expect(suspendRes.json().data.status).toBe('suspended');

    // DELETE while suspended -> 204
    const deleteRes = await app.inject({
      method: 'DELETE',
      url: `/v1/api/tenants/${created.id}`,
    });
    expect(deleteRes.statusCode).toBe(204);

    // GET after soft-delete -> 404
    const afterDeleteRes = await app.inject({
      method: 'GET',
      url: `/v1/api/tenants/${created.id}`,
    });
    expect(afterDeleteRes.statusCode).toBe(404);
    expect(afterDeleteRes.json().error.code).toBe('TENANT_NOT_FOUND');

    await app.close();
  });

  it('returns 409 on duplicate slug', async () => {
    const app = await buildApp({ tenantService });

    await app.inject({
      method: 'POST',
      url: '/v1/api/tenants',
      payload: { name: 'Douala North', slug: 'douala-north' },
    });

    const dupRes = await app.inject({
      method: 'POST',
      url: '/v1/api/tenants',
      payload: { name: 'Douala North 2', slug: 'douala-north' },
    });

    expect(dupRes.statusCode).toBe(409);
    expect(dupRes.json().error.code).toBe('TENANT_SLUG_CONFLICT');

    await app.close();
  });

  it('returns 400 on invalid UUID param', async () => {
    const app = await buildApp({ tenantService });

    const res = await app.inject({
      method: 'GET',
      url: '/v1/api/tenants/not-a-uuid',
    });

    expect(res.statusCode).toBe(400);
    expect(res.json().error.code).toBe('VALIDATION_ERROR');

    await app.close();
  });
});