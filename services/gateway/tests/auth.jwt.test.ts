import { describe, it, expect, beforeAll } from 'vitest';
import bcrypt from 'bcryptjs';
import { createLocalJWKSet, jwtVerify } from 'jose';
import { buildApp } from '../src/app.js';
import { InMemoryRefreshTokenStore } from '../src/repositories/token.repository.js';
import { AuthService, type UserIdentity, type UserLookup } from '../src/services/auth.service.js';

class InMemoryUserLookup implements UserLookup {
  private users = new Map<string, UserIdentity>();

  async seed(user: UserIdentity): Promise<void> {
    this.users.set(user.email, user);
  }

  async findByEmail(email: string): Promise<UserIdentity | null> {
    return this.users.get(email) ?? null;
  }
}

describe('Feature 12 — JWT RS256, JWKS & Refresh Token Rotation (ADR-0001)', () => {
  const userLookup = new InMemoryUserLookup();
  let app: Awaited<ReturnType<typeof buildApp>>;

  beforeAll(async () => {
    const passwordHash = await bcrypt.hash('StrongPass123!', 10);
    await userLookup.seed({
      id: 'usr-1001',
      email: 'citizen@dwms.org',
      passwordHash,
      role: 'CITIZEN',
      tenantId: 'tenant-douala-01',
    });

    const tokenStore = new InMemoryRefreshTokenStore();
    const authService = new AuthService(userLookup, tokenStore);
    app = await buildApp({ authService });
  });

  it('exposes public RSA key via GET /.well-known/jwks.json', async () => {
    const res = await app.inject({
      method: 'GET',
      url: '/.well-known/jwks.json',
    });

    expect(res.statusCode).toBe(200);
    const body = res.json();
    expect(Array.isArray(body.keys)).toBe(true);
    expect(body.keys[0]).toMatchObject({
      kty: 'RSA',
      alg: 'RS256',
      use: 'sig',
      kid: 'dwms-auth-key-1',
    });
    expect(body.keys[0].d).toBeUndefined(); // Private exponent must never be exposed
  });

  it('issues RS256 access token verifiable via JWKS with ADR-0001 iss, aud, and mandatory claims', async () => {
    const loginRes = await app.inject({
      method: 'POST',
      url: '/auth/login',
      payload: { email: 'citizen@dwms.org', password: 'StrongPass123!' },
    });

    expect(loginRes.statusCode).toBe(200);
    const tokens = loginRes.json();
    expect(tokens.token_type).toBe('Bearer');
    expect(typeof tokens.access_token).toBe('string');
    expect(typeof tokens.refresh_token).toBe('string');

    // Verify JWT using only the public JWKS endpoint (Zero-Trust microservice pattern)
    const jwksRes = await app.inject({ method: 'GET', url: '/.well-known/jwks.json' });
    const jwks = createLocalJWKSet(jwksRes.json());

    const { payload, protectedHeader } = await jwtVerify(tokens.access_token, jwks, {
      algorithms: ['RS256'],
      issuer: 'dwms-auth-service',
      audience: 'dwms-microservices',
    });

    expect(protectedHeader.alg).toBe('RS256');
    expect(payload.iss).toBe('dwms-auth-service');
    expect(payload.aud).toBe('dwms-microservices');
    expect(payload.sub).toBe('usr-1001');
    expect(payload.role).toBe('CITIZEN');
    expect(payload.tenant_id).toBe('tenant-douala-01');
    expect(typeof payload.exp).toBe('number');
    expect(typeof payload.iat).toBe('number');
    expect(typeof payload.jti).toBe('string');

    // Downstream microservice with wrong expected audience must reject the token
    await expect(
      jwtVerify(tokens.access_token, jwks, {
        algorithms: ['RS256'],
        issuer: 'dwms-auth-service',
        audience: 'wrong-audience',
      }),
    ).rejects.toThrow();
  });

  it('rotates refresh tokens and revokes the entire session family on reuse detection', async () => {
    const loginRes = await app.inject({
      method: 'POST',
      url: '/auth/login',
      payload: { email: 'citizen@dwms.org', password: 'StrongPass123!' },
    });
    const initialTokens = loginRes.json();

    // 1st legitimate refresh succeeds and issues new pair
    const refresh1 = await app.inject({
      method: 'POST',
      url: '/auth/refresh',
      payload: { refresh_token: initialTokens.refresh_token },
    });
    expect(refresh1.statusCode).toBe(200);
    const rotatedTokens = refresh1.json();
    expect(rotatedTokens.refresh_token).not.toBe(initialTokens.refresh_token);

    // Replay of already-used initial refresh token triggers reuse detection
    const replayAttempt = await app.inject({
      method: 'POST',
      url: '/auth/refresh',
      payload: { refresh_token: initialTokens.refresh_token },
    });
    expect(replayAttempt.statusCode).toBe(401);
    expect(replayAttempt.json().error).toBe('TOKEN_REUSE_DETECTED');

    // Subsequent attempt with the legitimate rotated token also fails (entire family revoked)
    const compromisedSessionAttempt = await app.inject({
      method: 'POST',
      url: '/auth/refresh',
      payload: { refresh_token: rotatedTokens.refresh_token },
    });
    expect(compromisedSessionAttempt.statusCode).toBe(401);
  });

  it('revokes refresh token family on POST /auth/logout', async () => {
    const loginRes = await app.inject({
      method: 'POST',
      url: '/auth/login',
      payload: { email: 'citizen@dwms.org', password: 'StrongPass123!' },
    });
    const tokens = loginRes.json();

    const logoutRes = await app.inject({
      method: 'POST',
      url: '/auth/logout',
      payload: { refresh_token: tokens.refresh_token },
    });
    expect(logoutRes.statusCode).toBe(204);

    const refreshAfterLogout = await app.inject({
      method: 'POST',
      url: '/auth/refresh',
      payload: { refresh_token: tokens.refresh_token },
    });
    expect(refreshAfterLogout.statusCode).toBe(401);
  });
});
