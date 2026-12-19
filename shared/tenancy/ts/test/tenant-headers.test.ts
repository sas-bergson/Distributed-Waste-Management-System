import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  GuardError,
  ULID_PATTERN,
  newUlid,
  guardRequest,
  registerTenantGuard,
  stripClientIdentity,
  type Headers,
  type VerifiedClaims,
} from '../src/tenant-headers.ts';

const A: VerifiedClaims = { sub: 'user-a', tenant_id: 'district-a' };
const verifyAs = (claims: VerifiedClaims) => async () => claims;
const rejectAll = async (): Promise<VerifiedClaims> => {
  throw new Error('bad signature');
};

describe('G1: client identity headers are always removed', () => {
  it('removes X-Tenant-Id and X-User-Id in any letter case', () => {
    const headers: Headers = { 'X-Tenant-Id': 'district-b', 'x-USER-id': 'admin', accept: 'application/json' };
    assert.deepEqual(stripClientIdentity(headers).sort(), ['X-Tenant-Id', 'x-USER-id']);
    assert.deepEqual(headers, { accept: 'application/json' });
  });
});

describe('G2: trusted headers come from the verified token', () => {
  it('T4: a spoofed X-Tenant-Id is replaced by the token tenant', async () => {
    const headers: Headers = { authorization: 'Bearer t', 'x-tenant-id': 'district-b' };
    await guardRequest(headers, verifyAs(A));
    assert.equal(headers['x-tenant-id'], 'district-a');
    assert.equal(headers['x-user-id'], 'user-a');
  });

  it('keeps an incoming X-Request-Id and creates one when absent', async () => {
    const kept: Headers = { authorization: 'Bearer t', 'x-request-id': 'req-7' };
    assert.equal((await guardRequest(kept, verifyAs(A))).requestId, 'req-7');
    const fresh: Headers = { authorization: 'Bearer t' };
    const { requestId } = await guardRequest(fresh, verifyAs(A));
    assert.match(requestId, ULID_PATTERN);
    assert.equal(fresh['x-request-id'], requestId);
  });

  it('T6: no token -> 401, and the spoofed header is already gone', async () => {
    const headers: Headers = { 'x-tenant-id': 'district-b' };
    await assert.rejects(guardRequest(headers, verifyAs(A)), (e: GuardError) => e.statusCode === 401);
    assert.equal(headers['x-tenant-id'], undefined);
  });

  it('T6: a token the verifier rejects -> 401 unauthorized', async () => {
    await assert.rejects(
      guardRequest({ authorization: 'Bearer forged' }, rejectAll),
      (e: GuardError) => e.statusCode === 401 && e.code === 'unauthorized',
    );
  });

  it('T6: claims without tenant_id -> 401, never an empty tenant header', async () => {
    const headers: Headers = { authorization: 'Bearer t' };
    await assert.rejects(guardRequest(headers, verifyAs({ sub: 'u', tenant_id: ' ' })), GuardError);
    assert.equal(headers['x-tenant-id'], undefined);
  });

  it('rejects other schemes and empty bearer values', async () => {
    for (const authorization of ['Basic abc', 'Bearer', 'Bearer   ']) {
      await assert.rejects(guardRequest({ authorization }, verifyAs(A)), GuardError);
    }
  });
});

describe('registerTenantGuard (gateway hook)', () => {
  type Hook = Parameters<Parameters<typeof registerTenantGuard>[0]['addHook']>[1];

  function setup(verify = verifyAs(A)) {
    let hook: Hook | undefined;
    registerTenantGuard({ addHook: (_n, h) => (hook = h) }, verify);
    const reply = { status: 0, headers: {} as Record<string, string>, body: undefined as unknown };
    const replyApi = {
      code(status: number) {
        reply.status = status;
        return {
          header(n: string, v: string) {
            reply.headers[n] = v;
          },
          send(body: unknown) {
            reply.body = body;
          },
        };
      },
    };
    return { run: (request: { headers: Headers; url: string }) => hook!(request, replyApi), reply };
  }

  it('answers 401 with the DWMS envelope and no-store', async () => {
    const { run, reply } = setup(rejectAll);
    await run({ url: '/v1/api/locations/reports', headers: { authorization: 'Bearer x', 'x-request-id': 'r1' } });
    assert.equal(reply.status, 401);
    assert.deepEqual(reply.body, {
      error: { code: 'unauthorized', message: 'Invalid access token.', request_id: 'r1' },
    });
    assert.equal(reply.headers['cache-control'], 'no-store');
    assert.equal(reply.headers['www-authenticate'], 'Bearer');
  });

  it('public paths skip authentication but still strip identity headers', async () => {
    const { run, reply } = setup(rejectAll);
    const request = { url: '/healthz?x=1', headers: { 'x-tenant-id': 'district-b' } as Headers };
    await run(request);
    assert.equal(reply.status, 0);
    assert.equal(request.headers['x-tenant-id'], undefined);
  });

  it('a valid request passes with trusted headers set', async () => {
    const { run, reply } = setup();
    const request = { url: '/v1/api/map/viewport', headers: { authorization: 'Bearer t' } as Headers };
    await run(request);
    assert.equal(reply.status, 0);
    assert.equal(request.headers['x-tenant-id'], 'district-a');
  });
});

describe('newUlid (G2 request id)', () => {
  it('is 26 Crockford base32 characters', () => {
    for (let i = 0; i < 50; i++) assert.match(newUlid(), ULID_PATTERN);
  });
  it('sorts by time, and encodes the timestamp in the first 10 characters', () => {
    assert.ok(newUlid(1_000) < newUlid(2_000));
    assert.equal(newUlid(0).slice(0, 10), '0000000000');
  });
  it('is random within the same millisecond', () => {
    assert.notEqual(newUlid(5), newUlid(5));
  });
});
