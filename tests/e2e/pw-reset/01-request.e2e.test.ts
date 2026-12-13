/**
 * Feature 13 — POST /api/v1/auth/password-reset/request
 * Contract: docs/api/gateway-password-reset.yaml (operationId requestPasswordReset)
 */
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import { confirmReset, requestReset, send } from './client';
import { RESET_CONFIRM_PATH, RESET_REQUEST_PATH, SPEC } from './config';
import type { Contract } from './contract';
import { assertDbReachable, closeDb, dbNow, seedResetToken, tokensOf } from './db';
import { contract, loadFixture, newCitizen, type TestCitizen } from './setup';
import { newRawToken } from './tokens';

const POST = 'post';
let c: Contract;
let citizen: TestCitizen;

beforeAll(async () => {
  c = contract();
  await assertDbReachable();
  citizen = await newCitizen('request');
});

afterAll(closeDb);

describe('request a reset — happy path', () => {
  it('answers 200 with the documented message for a registered email', async () => {
    const res = await requestReset(citizen.email);

    c.assertMatches(res, POST, RESET_REQUEST_PATH);
    expect(res.status).toBe(200);
    expect(res.body.message).toBe(SPEC.requestMessage);
  });

  it('answers an unknown email exactly like a registered one (no account enumeration)', async () => {
    const known = await requestReset(citizen.email);
    const unknown = await requestReset(`nobody.${Date.now()}@example.test`);

    c.assertMatches(unknown, POST, RESET_REQUEST_PATH);
    expect(unknown.status).toBe(known.status);
    expect(unknown.body).toEqual(known.body);
  });

  it('stores one unused token as a 64-character SHA-256 hex digest', async () => {
    const fresh = await newCitizen('digest');
    await requestReset(fresh.email);

    const rows = await tokensOf(fresh.citizenId);
    expect(rows).toHaveLength(1);
    expect(rows[0].token_hash).toMatch(/^[0-9a-f]{64}$/);
    expect(rows[0].used_at).toBeNull();
  });

  it('sets the token to expire 15 minutes after the request', async () => {
    const fresh = await newCitizen('ttl');
    const before = await dbNow();
    await requestReset(fresh.email);
    const after = await dbNow();

    const [row] = await tokensOf(fresh.citizenId);
    const ttl = SPEC.tokenTtlMinutes * 60_000;
    const toleranceMs = 60_000; // gateway and database clocks may differ slightly
    expect(row.expires_at.getTime()).toBeGreaterThanOrEqual(before.getTime() + ttl - toleranceMs);
    expect(row.expires_at.getTime()).toBeLessThanOrEqual(after.getTime() + ttl + toleranceMs);
  });

  it('finds the account whatever the letter case of the email (emails are case-insensitive, Feature 11)', async () => {
    const fresh = await newCitizen('case');
    const res = await requestReset(fresh.email.toUpperCase());

    expect(res.status).toBe(200);
    expect(await tokensOf(fresh.citizenId)).toHaveLength(1);
  });

  it('invalidates the previous unused token when a new one is requested', async () => {
    const fresh = await newCitizen('supersede');
    const oldToken = newRawToken();
    await seedResetToken(fresh.citizenId, oldToken);

    await requestReset(fresh.email);

    const res = await confirmReset(oldToken, 'Brand-New-Passw0rd-1');
    c.assertMatches(res, POST, RESET_CONFIRM_PATH);
    expect(res.status, 'a superseded token must no longer work').toBe(401);

    const rows = await tokensOf(fresh.citizenId);
    expect(rows.filter((row) => row.used_at === null), 'only the newest token may stay usable').toHaveLength(1);
  });
});

describe('request a reset — rejected bodies (400)', () => {
  const fixture = loadFixture('invalid-request-bodies.json');

  it.each(fixture.cases)('rejects: $name', async ({ body }) => {
    const res = await send('POST', RESET_REQUEST_PATH, { body });

    c.assertMatches(res, POST, RESET_REQUEST_PATH);
    expect(res.status).toBe(400);
  });

  it.each(fixture.rawCases ?? [])('rejects: $name', async ({ rawBody, contentType }) => {
    const res = await send('POST', RESET_REQUEST_PATH, {
      rawBody,
      headers: { 'content-type': contentType ?? 'application/json' },
    });

    expect(res.status).toBe(400);
    // Malformed JSON is the one 400 a schema validator never sees, so the
    // gateway's own error handler must still answer with the envelope.
    c.assertMatches(res, POST, RESET_REQUEST_PATH);
  });

  it('rejects an email longer than 254 characters', async () => {
    const longEmail = `${'a'.repeat(64)}@${'b'.repeat(63)}.${'c'.repeat(63)}.${'d'.repeat(57)}.test`;
    expect(longEmail.length).toBe(255);

    const res = await requestReset(longEmail);

    c.assertMatches(res, POST, RESET_REQUEST_PATH);
    expect(res.status).toBe(400);
  });
});

describe('request a reset — failure path', () => {
  it('creates no token when the body is rejected, even if it holds a registered email', async () => {
    const fresh = await newCitizen('rejected');

    const res = await send('POST', RESET_REQUEST_PATH, { body: { email: fresh.email, role: 'admin' } });

    expect(res.status).toBe(400);
    expect(await tokensOf(fresh.citizenId)).toHaveLength(0);
  });
});
