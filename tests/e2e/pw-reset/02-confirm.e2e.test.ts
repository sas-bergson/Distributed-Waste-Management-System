/**
 * Feature 13 — POST /api/v1/auth/password-reset/confirm
 * Contract: docs/api/gateway-password-reset.yaml (operationId confirmPasswordReset)
 */
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import { confirmReset, send } from './client';
import { RESET_CONFIRM_PATH, SPEC } from './config';
import type { Contract } from './contract';
import { assertDbReachable, closeDb, passwordHashOf, seedResetToken, tokensOf } from './db';
import { contract, fillPlaceholders, loadFixture, newCitizen } from './setup';
import { newRawToken } from './tokens';

const POST = 'post';
const NEW_PASSWORD = 'Brand-New-Passw0rd-2026';
let c: Contract;

beforeAll(async () => {
  c = contract();
  await assertDbReachable();
});

afterAll(closeDb);

/** A citizen holding one valid token the suite knows. */
async function citizenWithToken(label: string, options?: { expiresInMinutes?: number; used?: boolean }) {
  const citizen = await newCitizen(label);
  const token = newRawToken();
  await seedResetToken(citizen.citizenId, token, options);
  return { ...citizen, token, hashBefore: await passwordHashOf(citizen.citizenId) };
}

function expectInvalidToken(res: Awaited<ReturnType<typeof confirmReset>>) {
  c.assertMatches(res, POST, RESET_CONFIRM_PATH);
  expect(res.status).toBe(401);
  expect(res.body.error.code).toBe(SPEC.invalidTokenCode);
}

describe('confirm a reset — happy path', () => {
  it('answers 204 with no body, stores a new Argon2id hash and consumes the token', async () => {
    const citizen = await citizenWithToken('happy');

    const res = await confirmReset(citizen.token, NEW_PASSWORD);

    c.assertMatches(res, POST, RESET_CONFIRM_PATH);
    expect(res.status).toBe(204);
    expect(res.rawBody).toBe('');

    const hashAfter = await passwordHashOf(citizen.citizenId);
    expect(hashAfter, 'the password hash must change').not.toBe(citizen.hashBefore);
    expect(hashAfter, 'the spec requires Argon2id').toMatch(/^\$argon2id\$/);
    expect(hashAfter).not.toContain(NEW_PASSWORD);

    const [row] = await tokensOf(citizen.citizenId);
    expect(row.used_at, 'the token must be marked as consumed').not.toBeNull();
  });
});

describe('confirm a reset — tokens that must be refused (401)', () => {
  it('refuses a token that was already used (single use)', async () => {
    const citizen = await citizenWithToken('replay');
    expect((await confirmReset(citizen.token, NEW_PASSWORD)).status).toBe(204);
    const hashAfterFirstUse = await passwordHashOf(citizen.citizenId);

    expectInvalidToken(await confirmReset(citizen.token, 'Attacker-Passw0rd-2026'));
    expect(await passwordHashOf(citizen.citizenId), 'a replay must not change the password').toBe(hashAfterFirstUse);
  });

  it('refuses an expired token and leaves the password unchanged', async () => {
    const citizen = await citizenWithToken('expired', { expiresInMinutes: -1 });

    expectInvalidToken(await confirmReset(citizen.token, NEW_PASSWORD));
    expect(await passwordHashOf(citizen.citizenId)).toBe(citizen.hashBefore);
  });

  it('refuses a token already marked as used and leaves the password unchanged', async () => {
    const citizen = await citizenWithToken('consumed', { used: true });

    expectInvalidToken(await confirmReset(citizen.token, NEW_PASSWORD));
    expect(await passwordHashOf(citizen.citizenId)).toBe(citizen.hashBefore);
  });

  it('refuses a well-formed token that was never issued', async () => {
    expectInvalidToken(await confirmReset(newRawToken(), NEW_PASSWORD));
  });

  it('refuses the stored digest itself (the database copy must not work as a token)', async () => {
    const citizen = await citizenWithToken('digest-leak');
    const [row] = await tokensOf(citizen.citizenId);

    expectInvalidToken(await confirmReset(row.token_hash, NEW_PASSWORD));
    expect(await passwordHashOf(citizen.citizenId)).toBe(citizen.hashBefore);
  });
});

describe('confirm a reset — rejected bodies (400)', () => {
  const fixture = loadFixture('invalid-confirm-bodies.json');

  it('rejects every invalid body, and none of them consumes the valid token', async () => {
    const citizen = await citizenWithToken('bodies');

    for (const testCase of fixture.cases) {
      const body = fillPlaceholders(testCase.body, citizen.token);
      const res = await send('POST', RESET_CONFIRM_PATH, { body });

      expect(res.status, `case "${testCase.name}"`).toBe(400);
      c.assertMatches(res, POST, RESET_CONFIRM_PATH);
    }

    expect(await passwordHashOf(citizen.citizenId), 'no rejected body may change the password').toBe(citizen.hashBefore);
    const res = await confirmReset(citizen.token, NEW_PASSWORD);
    expect(res.status, 'the token must still work after only rejected attempts').toBe(204);
  });
});

describe('confirm a reset — isolation and concurrency', () => {
  it("one citizen's token never changes another citizen's password", async () => {
    const owner = await citizenWithToken('owner');
    const bystander = await citizenWithToken('bystander');

    expect((await confirmReset(owner.token, NEW_PASSWORD)).status).toBe(204);

    expect(await passwordHashOf(bystander.citizenId)).toBe(bystander.hashBefore);
    expect(await passwordHashOf(owner.citizenId)).not.toBe(owner.hashBefore);
  });

  it('two simultaneous confirmations of one token: exactly one wins', async () => {
    const citizen = await citizenWithToken('race');

    const results = await Promise.all([
      confirmReset(citizen.token, 'Racer-One-Passw0rd-1'),
      confirmReset(citizen.token, 'Racer-Two-Passw0rd-2'),
    ]);

    expect(results.map((r) => r.status).sort()).toEqual([204, 401]);
    for (const res of results) c.assertMatches(res, POST, RESET_CONFIRM_PATH);
  });
});
