import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import bcrypt from 'bcryptjs';
import { buildApp } from '../src/app.js';
import { InMemoryRefreshTokenStore } from '../src/repositories/token.repository.js';
import {
  AuthService,
  type UserIdentity,
  type UserLookup,
} from '../src/services/auth.service.js';

// Provisional Feature 16 values: `operator` is the non-admin role in PR #174.
// Replace it if the shared role decision (issue #197) chooses another name.
const tenantId = '00000000-0000-4000-8000-000000000016';
const operatorId = '00000000-0000-4000-8000-000000000017';
const newMemberId = '00000000-0000-4000-8000-000000000018';
const operatorEmail = 'operator@example.test';
const operatorPassword = 'Test-Only-Password-123!';

class InMemoryUserLookup implements UserLookup {
  private readonly users = new Map<string, UserIdentity>();

  async seed(user: UserIdentity): Promise<void> {
    this.users.set(user.email, user);
  }

  async findByEmail(email: string): Promise<UserIdentity | null> {
    return this.users.get(email) ?? null;
  }
}

describe('Feature 16 — RBAC and membership', () => {
  let app: Awaited<ReturnType<typeof buildApp>>;

  beforeAll(async () => {
    const userLookup = new InMemoryUserLookup();
    await userLookup.seed({
      id: operatorId,
      email: operatorEmail,
      passwordHash: await bcrypt.hash(operatorPassword, 4),
      role: 'operator', // Provisional until the shared role list is approved.
      tenantId,
    });

    const authService = new AuthService(
      userLookup,
      new InMemoryRefreshTokenStore(),
    );
    app = await buildApp({ authService });
  });

  afterAll(async () => {
    await app.close();
  });

  it('denies a non-admin tenant member from adding another member', async () => {
    const login = await app.inject({
      method: 'POST',
      url: '/auth/login',
      payload: { email: operatorEmail, password: operatorPassword },
    });

    expect(login.statusCode).toBe(200);
    const accessToken = login.json().access_token as string;
    expect(accessToken).toBeTruthy();

    const response = await app.inject({
      method: 'POST',
      url: `/v1/api/tenants/${tenantId}/members`,
      headers: { authorization: `Bearer ${accessToken}` },
      payload: { user_id: newMemberId, role: 'citizen' },
    });

    expect(response.statusCode).toBe(403);
    expect(response.json()).toMatchObject({
      error: {
        code: 'forbidden',
        request_id: expect.any(String),
      },
    });
    expect(response.headers['x-request-id']).toBe(
      response.json().error.request_id,
    );

    // A denied write must leave membership state unchanged.
    const members = await app.inject({
      method: 'GET',
      url: `/v1/api/tenants/${tenantId}/members`,
      headers: { authorization: `Bearer ${accessToken}` },
    });
    expect(members.statusCode).toBe(200);
    expect(members.json().items).not.toEqual(
      expect.arrayContaining([expect.objectContaining({ user_id: newMemberId })]),
    );
  });
});
