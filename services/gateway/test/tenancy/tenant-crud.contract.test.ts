import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import type { FastifyInstance } from 'fastify';

import { buildApp } from '../../src/app.js';

// ---------------------------------------------------------------------------
// Contract values the Tenancy group has not yet agreed on.
//
// These are centralised so that one agreed decision changes one line here
// instead of twenty assertions below. Each is raised in the PR #117 review and
// tracked in Discussion #116; the TEST role does not decide them alone.
// ---------------------------------------------------------------------------

// Review asks whether the course convention is `/v1/api` rather than `/api/v1`.
// Pending confirmation from 15/IMP and the maintainer.
const API_PREFIX = '/api/v1';

// Other open contracts in the repository use lower snake case for error codes
// (see PR #264). Pending one shared decision across 15/IMP, 16/IMP and 17/IMP.
const ERROR_VALIDATION = 'VALIDATION_ERROR';
const ERROR_TENANT_NOT_FOUND = 'TENANT_NOT_FOUND';

// Feature 12 issues RS256 tokens verified through JWKS, so a literal string is
// not a real token and will not exercise the auth boundary. These read from the
// environment so the suite can be pointed at a real fixture once Feature 12
// merges. Until then these cases are expected to fail.
const adminToken = process.env.DWMS_TEST_ADMIN_TOKEN ?? 'replace-with-signed-admin-token';
const memberToken = process.env.DWMS_TEST_MEMBER_TOKEN ?? 'replace-with-signed-member-token';
const otherTenantToken =
  process.env.DWMS_TEST_OTHER_TENANT_TOKEN ?? 'replace-with-signed-other-tenant-token';

const bearer = (token: string) => ({ authorization: `Bearer ${token}` });

const UNKNOWN_TENANT_ID = '00000000-0000-4000-8000-000000000404';

describe('Tenant CRUD contract', () => {
  let app: FastifyInstance;
  let slugCounter = 0;

  beforeAll(async () => {
    // The tenancy implementation and the Feature 12 authentication fixture are
    // supplied by the implementation team. These tests define their HTTP
    // contract before that implementation is merged.
    app = await buildApp({});
  });

  afterAll(async () => {
    await app.close();
  });

  // Each test creates its own tenant so that one failure does not cascade into
  // the tests after it. Review point 8 on PR #117.
  const newTenantPayload = () => {
    slugCounter += 1;
    return {
      name: `Demo Municipality ${slugCounter}`,
      slug: `demo-municipality-${slugCounter}`,
    };
  };

  const createTenant = async () => {
    const payload = newTenantPayload();
    const response = await app.inject({
      method: 'POST',
      url: `${API_PREFIX}/tenants`,
      headers: bearer(adminToken),
      payload,
    });

    return { payload, response };
  };

  describe('creation', () => {
    it('creates a tenant and returns its identity', async () => {
      const { payload, response } = await createTenant();

      expect(response.statusCode).toBe(201);

      const body = response.json();
      expect(body.tenant).toMatchObject(payload);
      expect(body.tenant.id).toEqual(expect.any(String));
      expect(body.tenant.created_at).toEqual(expect.any(String));
    });

    it('returns a Location header pointing at the created tenant', async () => {
      const { response } = await createTenant();

      expect(response.statusCode).toBe(201);
      expect(response.headers.location).toBe(
        `${API_PREFIX}/tenants/${response.json().tenant.id}`,
      );
    });
  });

  describe('retrieval', () => {
    it('retrieves a tenant by id', async () => {
      const { payload, response: created } = await createTenant();
      const tenantId = created.json().tenant.id;

      const response = await app.inject({
        method: 'GET',
        url: `${API_PREFIX}/tenants/${tenantId}`,
        headers: bearer(adminToken),
      });

      expect(response.statusCode).toBe(200);
      expect(response.json().tenant).toMatchObject({ id: tenantId, ...payload });
    });

    it('lists tenants visible to the authenticated operator', async () => {
      const { payload, response: created } = await createTenant();
      const tenantId = created.json().tenant.id;

      const response = await app.inject({
        method: 'GET',
        url: `${API_PREFIX}/tenants`,
        headers: bearer(adminToken),
      });

      expect(response.statusCode).toBe(200);
      expect(response.json().tenants).toEqual(
        expect.arrayContaining([expect.objectContaining({ id: tenantId, ...payload })]),
      );
    });

    it('returns not found for an unknown tenant', async () => {
      const response = await app.inject({
        method: 'GET',
        url: `${API_PREFIX}/tenants/${UNKNOWN_TENANT_ID}`,
        headers: bearer(adminToken),
      });

      expect(response.statusCode).toBe(404);
      expect(response.json()).toMatchObject({
        error: { code: ERROR_TENANT_NOT_FOUND },
      });
    });
  });

  describe('update', () => {
    it('updates a tenant', async () => {
      const { payload, response: created } = await createTenant();
      const tenantId = created.json().tenant.id;

      const response = await app.inject({
        method: 'PATCH',
        url: `${API_PREFIX}/tenants/${tenantId}`,
        headers: bearer(adminToken),
        payload: { name: 'Updated Municipality' },
      });

      expect(response.statusCode).toBe(200);
      expect(response.json().tenant).toMatchObject({
        id: tenantId,
        name: 'Updated Municipality',
        slug: payload.slug,
      });
    });
  });

  describe('deletion', () => {
    it('deletes a tenant', async () => {
      const { response: created } = await createTenant();

      const response = await app.inject({
        method: 'DELETE',
        url: `${API_PREFIX}/tenants/${created.json().tenant.id}`,
        headers: bearer(adminToken),
      });

      expect(response.statusCode).toBe(204);
    });

    it('no longer returns a deleted tenant', async () => {
      const { response: created } = await createTenant();
      const tenantId = created.json().tenant.id;

      await app.inject({
        method: 'DELETE',
        url: `${API_PREFIX}/tenants/${tenantId}`,
        headers: bearer(adminToken),
      });

      const response = await app.inject({
        method: 'GET',
        url: `${API_PREFIX}/tenants/${tenantId}`,
        headers: bearer(adminToken),
      });

      expect(response.statusCode).toBe(404);
      expect(response.json()).toMatchObject({
        error: { code: ERROR_TENANT_NOT_FOUND },
      });
    });
  });

  describe('validation', () => {
    // Review point 2: 422 for syntactically valid JSON carrying invalid field
    // values, and 400 reserved for a request body that cannot be parsed.
    it('rejects valid JSON with invalid field values', async () => {
      const response = await app.inject({
        method: 'POST',
        url: `${API_PREFIX}/tenants`,
        headers: bearer(adminToken),
        payload: { name: '', slug: 'NOT A SLUG' },
      });

      expect(response.statusCode).toBe(422);
      expect(response.json()).toMatchObject({
        error: { code: ERROR_VALIDATION },
      });
    });

    it('rejects a malformed request body', async () => {
      const response = await app.inject({
        method: 'POST',
        url: `${API_PREFIX}/tenants`,
        headers: {
          ...bearer(adminToken),
          'content-type': 'application/json',
        },
        payload: '{"name": "Broken"',
      });

      expect(response.statusCode).toBe(400);
    });

    it('includes a request id in the error envelope', async () => {
      const response = await app.inject({
        method: 'GET',
        url: `${API_PREFIX}/tenants/${UNKNOWN_TENANT_ID}`,
        headers: bearer(adminToken),
      });

      expect(response.json().error.request_id).toEqual(expect.any(String));
    });
  });

  describe('authentication and authorisation', () => {
    it('rejects a request with no token', async () => {
      const response = await app.inject({
        method: 'GET',
        url: `${API_PREFIX}/tenants`,
      });

      expect(response.statusCode).toBe(401);
    });

    it('forbids a non-admin from creating a tenant', async () => {
      const response = await app.inject({
        method: 'POST',
        url: `${API_PREFIX}/tenants`,
        headers: bearer(memberToken),
        payload: newTenantPayload(),
      });

      expect(response.statusCode).toBe(403);
    });

    it('forbids a non-admin from updating a tenant', async () => {
      const { response: created } = await createTenant();

      const response = await app.inject({
        method: 'PATCH',
        url: `${API_PREFIX}/tenants/${created.json().tenant.id}`,
        headers: bearer(memberToken),
        payload: { name: 'Should Not Apply' },
      });

      expect(response.statusCode).toBe(403);
    });

    it('forbids a non-admin from deleting a tenant', async () => {
      const { response: created } = await createTenant();

      const response = await app.inject({
        method: 'DELETE',
        url: `${API_PREFIX}/tenants/${created.json().tenant.id}`,
        headers: bearer(memberToken),
      });

      expect(response.statusCode).toBe(403);
    });

    it('does not expose a tenant to a caller from another tenant', async () => {
      const { response: created } = await createTenant();

      const response = await app.inject({
        method: 'GET',
        url: `${API_PREFIX}/tenants/${created.json().tenant.id}`,
        headers: bearer(otherTenantToken),
      });

      // Whether cross-tenant access is denied with 403 or hidden with 404 is a
      // Feature 17 decision: 404 avoids confirming that the tenant exists.
      // Narrow this to a single status once the group agrees.
      expect([403, 404]).toContain(response.statusCode);
    });
  });
});
