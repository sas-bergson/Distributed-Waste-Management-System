/**
 * 12/TEST, part 1: login and the access token contract (ADR-0001).
 *
 * Black-box tests: they only talk to the running gateway over HTTP,
 * exactly like a mobile app, a browser, or an attacker would.
 */
import { beforeAll, describe, expect, it } from 'vitest';
import { decodeJwt, decodeProtectedHeader } from 'jose';
import { ADR, AUTH_PREFIX, REGISTER_PATH, TEST_EMAIL } from './config';
import { login, loginOrThrow, request, verifyLikeAMicroservice, type TokenPair } from './client';

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const PRIVATE_RSA_FIELDS = ['d', 'p', 'q', 'dp', 'dq', 'qi'];

describe('the gateway is up and publishes its public keys', () => {
  it('GET /healthz answers 200', async () => {
    const res = await request('GET', '/healthz');
    expect(res.status).toBe(200);
  });

  it('GET /.well-known/jwks.json lists RS256 signing keys, each with a kid', async () => {
    const res = await request('GET', '/.well-known/jwks.json');
    expect(res.status).toBe(200);
    expect(Array.isArray(res.body.keys)).toBe(true);
    expect(res.body.keys.length).toBeGreaterThan(0);
    for (const key of res.body.keys) {
      expect(key).toMatchObject({ kty: 'RSA', alg: 'RS256', use: 'sig' });
      expect(typeof key.kid).toBe('string');
    }
  });

  it('the JWKS never leaks private key material', async () => {
    const res = await request('GET', '/.well-known/jwks.json');
    for (const key of res.body.keys) {
      for (const field of PRIVATE_RSA_FIELDS) {
        expect(key, `JWKS exposes the private RSA field "${field}"`).not.toHaveProperty(field);
      }
    }
  });

  it('the RSA keys are at least 2048 bits long', async () => {
    const res = await request('GET', '/.well-known/jwks.json');
    for (const key of res.body.keys) {
      const modulusBits = Buffer.from(key.n, 'base64url').length * 8;
      expect(modulusBits).toBeGreaterThanOrEqual(2048);
    }
  });
});

describe('login issues an access token that follows ADR-0001', () => {
  let tokens: TokenPair;

  beforeAll(async () => {
    tokens = await loginOrThrow();
  });

  it('answers with a Bearer token pair that lasts 15 minutes', () => {
    expect(tokens.token_type).toBe('Bearer');
    expect(typeof tokens.access_token).toBe('string');
    expect(typeof tokens.refresh_token).toBe('string');
    expect(tokens.expires_in).toBe(ADR.accessTokenSeconds);
  });

  it('the access token is signed with RS256 and verifies against the JWKS', async () => {
    const header = decodeProtectedHeader(tokens.access_token);
    expect(header.alg).toBe('RS256');
    expect(typeof header.kid).toBe('string');
    await expect(verifyLikeAMicroservice(tokens.access_token)).resolves.toBeTruthy();
  });

  it('it carries every claim ADR-0001 requires', () => {
    const claims = decodeJwt(tokens.access_token);
    expect(claims.iss).toBe(ADR.issuer);
    expect(claims.aud).toBe(ADR.audience);
    expect(claims.sub).toMatch(UUID);
    expect(ADR.roles).toContain(claims.role);
    expect(typeof claims.tenant_id).toBe('string');
    expect(String(claims.tenant_id).length).toBeGreaterThan(0);
    expect(claims.jti).toMatch(UUID);
  });

  it('it expires exactly 15 minutes after it was issued, and was issued just now', () => {
    const { iat, exp } = decodeJwt(tokens.access_token);
    // 1 second of slack: iat and exp can be stamped on either side of a clock tick.
    expect(Math.abs(exp! - iat! - ADR.accessTokenSeconds)).toBeLessThanOrEqual(1);
    expect(Math.abs(iat! - Date.now() / 1000)).toBeLessThanOrEqual(ADR.clockToleranceSeconds);
  });

  it('every login gets a new, unique jti', async () => {
    const second = await loginOrThrow();
    expect(decodeJwt(second.access_token).jti).not.toBe(decodeJwt(tokens.access_token).jti);
  });

  it('the refresh token is opaque (not a JWT) and has at least 256 bits of randomness', () => {
    expect(tokens.refresh_token.split('.')).toHaveLength(1);
    expect(Buffer.from(tokens.refresh_token, 'base64url').length).toBeGreaterThanOrEqual(32);
  });
});

describe('login refuses bad input without revealing who has an account', () => {
  it('a wrong password gets 401 and no tokens', async () => {
    const res = await login(TEST_EMAIL, 'Wrong-Password-999');
    expect(res.status).toBe(401);
    expect(JSON.stringify(res.body)).not.toContain('access_token');
  });

  it('an unknown email gets exactly the same answer as a wrong password', async () => {
    const wrongPassword = await login(TEST_EMAIL, 'Wrong-Password-999');
    const unknownEmail = await login(`nobody-${Date.now()}@example.test`, 'Wrong-Password-999');
    expect(unknownEmail.status).toBe(wrongPassword.status);
    expect(unknownEmail.body).toEqual(wrongPassword.body);
  });

  it('a request with a missing password gets 400, not a crash', async () => {
    const res = await request('POST', `${AUTH_PREFIX}/login`, { email: TEST_EMAIL });
    expect(res.status).toBe(400);
  });

  it('the email is matched without caring about capital letters', async () => {
    const res = await login(TEST_EMAIL.toUpperCase());
    expect(res.status).toBe(200);
  });
});

describe('Features 11 + 12 together: a citizen who registers can log in', () => {
  it('register a new citizen, then log in with the same email and password', async () => {
    const email = `e2e-${Date.now()}@example.test`;
    const password = 'E2e-New-Citizen-123';

    const registered = await request('POST', REGISTER_PATH, {
      full_name: 'E2E Test Citizen',
      email,
      password,
    });
    expect(registered.status).toBe(201);

    const loggedIn = await login(email, password);
    expect(loggedIn.status, 'a citizen who just registered cannot log in').toBe(200);
  });
});
