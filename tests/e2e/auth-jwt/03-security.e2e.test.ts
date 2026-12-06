/**
 * 12/TEST, part 3: attacks. Each test plays a known attack against the
 * login system and checks that it fails.
 *
 * The token-forgery tests need a route that requires a valid token
 * (PROTECTED_PATH). Until the gateway has one, they are skipped, not failed.
 */
import { beforeAll, describe, expect, it } from 'vitest';
import { createPublicKey, generateKeyPairSync } from 'node:crypto';
import { SignJWT, decodeJwt, decodeProtectedHeader, importPKCS8 } from 'jose';
import { PROTECTED_PATH, TEST_EMAIL } from './config';
import { login, loginOrThrow, request } from './client';

const b64url = (value: object) => Buffer.from(JSON.stringify(value)).toString('base64url');
const callProtected = (token: string, scheme = 'Bearer') =>
  request('GET', PROTECTED_PATH, undefined, { authorization: `${scheme} ${token}` });

describe.skipIf(!PROTECTED_PATH)('forged tokens are rejected by a protected route', () => {
  let realToken: string;
  let realClaims: Record<string, unknown>;
  let realKid: string;

  beforeAll(async () => {
    realToken = (await loginOrThrow()).access_token;
    realClaims = decodeJwt(realToken);
    realKid = decodeProtectedHeader(realToken).kid as string;
  });

  it('control check: a genuine token is accepted', async () => {
    expect((await callProtected(realToken)).status).toBe(200);
  });

  it('no token at all → 401', async () => {
    expect((await request('GET', PROTECTED_PATH)).status).toBe(401);
  });

  it('attack: "alg: none" (a token with no signature) → 401', async () => {
    const forged = `${b64url({ alg: 'none', typ: 'JWT' })}.${b64url({ ...realClaims, role: 'admin' })}.`;
    expect((await callProtected(forged)).status).toBe(401);
  });

  it('attack: change the role to admin but keep the old signature → 401', async () => {
    const [header, , signature] = realToken.split('.');
    const forged = `${header}.${b64url({ ...realClaims, role: 'admin' })}.${signature}`;
    expect((await callProtected(forged)).status).toBe(401);
  });

  it('attack: HS256 "key confusion", signed with the PUBLIC key as the secret → 401', async () => {
    const { body } = await request('GET', '/.well-known/jwks.json');
    const publicPem = createPublicKey({ key: body.keys[0], format: 'jwk' })
      .export({ type: 'spki', format: 'pem' })
      .toString();
    const forged = await new SignJWT({ ...realClaims, role: 'admin' })
      .setProtectedHeader({ alg: 'HS256', kid: realKid, typ: 'JWT' })
      .sign(new TextEncoder().encode(publicPem));
    expect((await callProtected(forged)).status).toBe(401);
  });

  it("attack: a token signed with the attacker's own RSA key, reusing the real kid → 401", async () => {
    const { privateKey } = generateKeyPairSync('rsa', {
      modulusLength: 2048,
      privateKeyEncoding: { type: 'pkcs8', format: 'pem' },
      publicKeyEncoding: { type: 'spki', format: 'pem' },
    });
    const forged = await new SignJWT({ ...realClaims, role: 'admin' })
      .setProtectedHeader({ alg: 'RS256', kid: realKid, typ: 'JWT' })
      .sign(await importPKCS8(privateKey, 'RS256'));
    expect((await callProtected(forged)).status).toBe(401);
  });

  it('a genuine token sent with the wrong scheme ("Basic") → 401', async () => {
    expect((await callProtected(realToken, 'Basic')).status).toBe(401);
  });
});

describe('protection against password guessing', () => {
  it('an unknown email is not answered noticeably faster than a wrong password (timing leak)', async () => {
    const timeLogin = async (email: string) => {
      const start = performance.now();
      await login(email, 'Wrong-Password-999');
      return performance.now() - start;
    };
    const median = (values: number[]) => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)];

    const knownEmail: number[] = [];
    const unknownEmail: number[] = [];
    for (let i = 0; i < 5; i++) {
      knownEmail.push(await timeLogin(TEST_EMAIL));
      unknownEmail.push(await timeLogin(`nobody-${i}-${Date.now()}@example.test`));
    }

    // If unknown emails come back in less than half the time, an attacker can
    // tell which emails have accounts just by using a stopwatch.
    expect(
      median(unknownEmail),
      `unknown email ${median(unknownEmail).toFixed(0)} ms vs wrong password ${median(knownEmail).toFixed(0)} ms`,
    ).toBeGreaterThan(median(knownEmail) * 0.5);
  });

  it('20 wrong passwords in a row for one email trigger 429 Too Many Requests', async () => {
    // A throwaway address, so a lockout cannot block the test account used by other tests.
    const victim = `bruteforce-${Date.now()}@example.test`;
    const statuses: number[] = [];
    for (let attempt = 0; attempt < 20; attempt++) {
      statuses.push((await login(victim, `Guess-${attempt}-Password`)).status);
    }
    expect(statuses, 'no rate limiting after 20 wrong passwords').toContain(429);
  });
});
