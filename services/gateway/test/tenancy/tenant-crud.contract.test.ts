import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import type { FastifyInstance } from 'fastify';

import { buildApp } from '../../src/app.js';

const accessToken = process.env.DWMS_TEST_ACCESS_TOKEN ?? 'test-token';
const authHeaders = {
  authorization: `Bearer ${accessToken}`,
};

const tenantPayload = {
  name: 'Demo Municipality',
  slug: 'demo-municipality',
};

describe.sequential('Tenant CRUD contract', () => {
  let app: FastifyInstance;
  let tenantId: string;

  beforeAll(async () => {
    // The tenancy implementation and Feature 12 authentication fixture are
    // supplied by the implementation team. These tests define their HTTP
    // contract before that implementation is merged.
    app = await buildApp({});
  });

  afterAll(async () => {
    await app.close();
  });

  it('creates a tenant and returns its identity', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/api/v1/tenants',
      headers: authHeaders,
      payload: tenantPayload,
    });

    expect(response.statusCode).toBe(201);

    const body = response.json();
    expect(body.tenant).toMatchObject(tenantPayload);
    expect(body.tenant.id).toEqual(expect.any(String));
    expect(body.tenant.created_at).toEqual(expect.any(String));

    tenantId = body.tenant.id;
  });

  it('retrieves a tenant by id', async () => {
    const response = await app.inject({
      method: 'GET',
      url: `/api/v1/tenants/${tenantId}`,
      headers: authHeaders,
    });

    expect(response.statusCode).toBe(200);
    expect(response.json().tenant).toMatchObject({
      id: tenantId,
      ...tenantPayload,
    });
  });

  it('lists tenants visible to the authenticated operator', async () => {
    const response = await app.inject({
      method: 'GET',
      url: '/api/v1/tenants',
      headers: authHeaders,
    });

    expect(response.statusCode).toBe(200);
    expect(response.json().tenants).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: tenantId,
          ...tenantPayload,
        }),
      ]),
    );
  });

  it('updates a tenant', async () => {
    const response = await app.inject({
      method: 'PATCH',
      url: `/api/v1/tenants/${tenantId}`,
      headers: authHeaders,
      payload: {
        name: 'Updated Municipality',
      },
    });

    expect(response.statusCode).toBe(200);
    expect(response.json().tenant).toMatchObject({
      id: tenantId,
      name: 'Updated Municipality',
      slug: tenantPayload.slug,
    });
  });

  it('rejects invalid tenant input', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/api/v1/tenants',
      headers: authHeaders,
      payload: {
        name: '',
        slug: 'NOT A SLUG',
      },
    });

    expect(response.statusCode).toBe(400);
    expect(response.json()).toMatchObject({
      error: {
        code: 'VALIDATION_ERROR',
      },
    });
  });

  it('returns not found for an unknown tenant', async () => {
    const response = await app.inject({
      method: 'GET',
      url: '/api/v1/tenants/00000000-0000-4000-8000-000000000404',
      headers: authHeaders,
    });

    expect(response.statusCode).toBe(404);
    expect(response.json()).toMatchObject({
      error: {
        code: 'TENANT_NOT_FOUND',
      },
    });
  });

  it('deletes a tenant', async () => {
    const response = await app.inject({
      method: 'DELETE',
      url: `/api/v1/tenants/${tenantId}`,
      headers: authHeaders,
    });

    expect(response.statusCode).toBe(204);
  });
});
