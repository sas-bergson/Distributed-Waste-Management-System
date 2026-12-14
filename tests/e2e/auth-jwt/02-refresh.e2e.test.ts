/**
 * 12/TEST, part 2: refresh-token rotation, reuse detection and logout (ADR-0001).
 *
 * Story to keep in mind: a refresh token is a "voucher" for new wristbands.
 * Each voucher works once. If a used voucher shows up again, someone stole it,
 * so the whole chain of vouchers (the "family") must be cancelled.
 */
import { describe, expect, it } from 'vitest';
import { randomBytes } from 'node:crypto';
import { decodeJwt } from 'jose';
import { AUTH_PREFIX } from './config';
import { loginOrThrow, logout, refresh, request, verifyLikeAMicroservice } from './client';

describe('refresh rotates the token pair', () => {
  it('a valid refresh token gives a brand-new pair for the same user', async () => {
    const first = await loginOrThrow();
    const res = await refresh(first.refresh_token);

    expect(res.status).toBe(200);
    expect(res.body.refresh_token).not.toBe(first.refresh_token);
    expect(res.body.access_token).not.toBe(first.access_token);
    await expect(verifyLikeAMicroservice(res.body.access_token)).resolves.toBeTruthy();
    expect(decodeJwt(res.body.access_token).sub).toBe(decodeJwt(first.access_token).sub);
  });

  it('a refresh token works only once', async () => {
    const first = await loginOrThrow();
    expect((await refresh(first.refresh_token)).status).toBe(200);
    expect((await refresh(first.refresh_token)).status).toBe(401);
  });
});

describe('reuse detection: a replayed refresh token kills the whole session family', () => {
  it('after a replay, even the newest refresh token of that session stops working', async () => {
    const first = await loginOrThrow();
    const rotated = await refresh(first.refresh_token); // the real user refreshes normally
    expect(rotated.status).toBe(200);

    const replay = await refresh(first.refresh_token); // an attacker replays the stolen old token
    expect(replay.status).toBe(401);

    const afterAttack = await refresh(rotated.body.refresh_token); // the whole family is now revoked
    expect(afterAttack.status, 'the session family was not revoked after token reuse').toBe(401);
  });

  it('a replay in one session does not log the user out of their other sessions', async () => {
    const phone = await loginOrThrow();
    const laptop = await loginOrThrow();

    await refresh(phone.refresh_token);
    await refresh(phone.refresh_token); // replay → the phone's family is revoked

    expect((await refresh(laptop.refresh_token)).status).toBe(200);
  });

  it('two refreshes at the same moment cannot create two separate sessions', async () => {
    const first = await loginOrThrow();
    const results = await Promise.all([refresh(first.refresh_token), refresh(first.refresh_token)]);

    const newRefreshTokens = new Set(
      results.filter((r) => r.status === 200).map((r) => r.body.refresh_token),
    );
    expect(newRefreshTokens.size, 'one refresh token was redeemed twice').toBeLessThanOrEqual(1);
  });
});

describe('logout and bad refresh tokens', () => {
  it('after logout the refresh token is dead', async () => {
    const session = await loginOrThrow();
    const out = await logout(session.refresh_token);
    expect([200, 204]).toContain(out.status);
    expect((await refresh(session.refresh_token)).status).toBe(401);
  });

  it('a made-up refresh token is rejected with 401', async () => {
    const fake = randomBytes(32).toString('base64url');
    expect((await refresh(fake)).status).toBe(401);
  });

  it('a request without a refresh token gets 400', async () => {
    const res = await request('POST', `${AUTH_PREFIX}/refresh`, {});
    expect(res.status).toBe(400);
  });
});
