/**
 * Feature 13 seen from the user's side: a reset only matters if login
 * (Feature 12) honours it. These tests cross the boundary between
 * Features 11, 12 and 13, which no single-feature suite covers.
 *
 * - New password works, old one does not: the purpose of a reset.
 * - Sessions opened before the reset end: ADR-0001 (docs/architecture/adr,
 *   PR #17) requires a password change to revoke the refresh-token family.
 */
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import { confirmReset, login, refresh } from './client';
import { AUTH_PREFIX } from './config';
import { assertDbReachable, closeDb, seedResetToken } from './db';
import { newCitizen, type TestCitizen } from './setup';
import { newRawToken } from './tokens';

const NEW_PASSWORD = 'After-Reset-Passw0rd-2026';
let citizen: TestCitizen;
let refreshTokenBeforeReset: string | undefined;
let loginBeforeResetStatus: number;

beforeAll(async () => {
  await assertDbReachable();
  citizen = await newCitizen('cross');

  const before = await login(citizen.email, citizen.password);
  loginBeforeResetStatus = before.status;
  refreshTokenBeforeReset = before.body?.refresh_token;

  const token = newRawToken();
  await seedResetToken(citizen.citizenId, token);
  const reset = await confirmReset(token, NEW_PASSWORD);
  if (reset.status !== 204) {
    throw new Error(`Setup failed: confirm returned ${reset.status}; see 02-confirm.e2e.test.ts.`);
  }
});

afterAll(closeDb);

describe('a reset as login sees it (Features 11 → 13 → 12)', () => {
  it('a newly registered citizen can log in before any reset', () => {
    expect(
      loginBeforeResetStatus,
      `login at ${AUTH_PREFIX}/login refused a citizen registered through Feature 11; ` +
        'registration and login must use the same account store',
    ).toBe(200);
  });

  it('logs in with the new password after the reset', async () => {
    const res = await login(citizen.email, NEW_PASSWORD);
    expect(res.status, 'the password set by the reset must be the one login checks').toBe(200);
  });

  it('refuses the old password after the reset', async () => {
    const res = await login(citizen.email, citizen.password);
    expect(res.status, 'the old password must stop working once reset').toBe(401);
  });

  it('ends sessions opened before the reset (refresh token revoked, ADR-0001)', async () => {
    expect(refreshTokenBeforeReset, 'no refresh token was issued before the reset').toBeTypeOf('string');
    const res = await refresh(refreshTokenBeforeReset!);
    expect(res.status, 'a refresh token issued before a password reset must be rejected').toBe(401);
  });
});
