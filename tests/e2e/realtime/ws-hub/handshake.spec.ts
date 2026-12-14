import { describe, expect, it } from 'vitest';
import {
  GATEWAY_URL,
  HAS_CREDENTIALS,
  HELLO_WITHIN_MS,
  LIMITS,
  PATHS,
  PROTOCOL_VERSION,
  RUN_SLOW,
  TOKEN_A,
} from './contract';
import { mustGetTicket, openSocket, requestTicket, unknownTicket } from './helpers';

/**
 * Scenarios 1 to 4 of the protocol page: the ticket and the upgrade.
 * The blocks without credentials run by default and fail until the hub exists.
 */

describe('S1 ticket endpoint refuses callers without a valid access token', () => {
  it('no Authorization header -> 401', async () => {
    const { status } = await requestTicket(undefined);
    expect(status).toBe(401);
  });

  it('a malformed Bearer token -> 401', async () => {
    const { status } = await requestTicket('not-a-jwt');
    expect(status).toBe(401);
  });
});

describe('S1 the upgrade is refused before it happens (HTTP 401, not a close code)', () => {
  it('no ticket', async () => {
    const h = await openSocket({});
    expect(h).toMatchObject({ kind: 'rejected', status: 401 });
  });

  it('a well-formed ticket that was never issued', async () => {
    const h = await openSocket({ ticket: unknownTicket() });
    expect(h).toMatchObject({ kind: 'rejected', status: 401 });
  });

  it.each([
    ['empty value', ''],
    ['non-ASCII and spaces', 'tick et/é?&='],
    ['10 000 characters', 'a'.repeat(10_000)],
  ])('a malformed ticket (%s) is never upgraded', async (_name, ticket) => {
    const h = await openSocket({ ticket });
    // 401 is what the page specifies for an unknown ticket; 400 is an acceptable stricter answer.
    expect(h.kind).toBe('rejected');
    if (h.kind === 'rejected') expect([400, 401]).toContain(h.status);
  });
});

describe.skipIf(!HAS_CREDENTIALS)('credentialed handshake (needs DWMS_TENANT_A_TOKEN)', () => {
  it('S1 ticket endpoint answers 201 with an opaque ticket and expires_in', async () => {
    const { status, body } = await requestTicket(TOKEN_A);
    expect(status).toBe(201);
    expect(body?.expires_in).toBe(LIMITS.ticketTtlSeconds);
    // 256 bits, opaque: at least 43 base64url characters and no JWT structure.
    expect(body?.ticket).toMatch(/^[A-Za-z0-9_-]{43,}$/);
  });

  it('S2 a ticket works once: the second use gets 401', async () => {
    const ticket = await mustGetTicket(TOKEN_A!);
    const first = await openSocket({ ticket });
    expect(first.kind).toBe('open');
    if (first.kind === 'open') first.session.close();

    const second = await openSocket({ ticket });
    expect(second).toMatchObject({ kind: 'rejected', status: 401 });
  });

  it('S3 an origin that is not allowed gets 403', async () => {
    const ticket = await mustGetTicket(TOKEN_A!);
    const h = await openSocket({ ticket, origin: 'https://evil.example' });
    expect(h).toMatchObject({ kind: 'rejected', status: 403 });
  });

  it('S3 control: a normal browser origin is accepted', async () => {
    // Without this, the test above would also pass if every upgrade were refused.
    const ticket = await mustGetTicket(TOKEN_A!);
    const h = await openSocket({ ticket, origin: 'http://localhost:3000' });
    expect(h.kind).toBe('open');
    if (h.kind === 'open') h.session.close();
  });

  it('a plain HTTP GET without Upgrade gets 426', async () => {
    const ticket = await mustGetTicket(TOKEN_A!);
    const res = await fetch(`${GATEWAY_URL}${PATHS.ws}?ticket=${encodeURIComponent(ticket)}`);
    expect(res.status).toBe(426);
  });

  it('S4 a valid ticket upgrades and `hello` arrives within 1 s', async () => {
    const ticket = await mustGetTicket(TOKEN_A!);
    const h = await openSocket({ ticket });
    expect(h.kind).toBe('open');
    if (h.kind !== 'open') return;
    const hello = await h.session.nextOfType('hello', HELLO_WITHIN_MS);
    expect(hello).toMatchObject({ v: PROTOCOL_VERSION, type: 'hello' });
    expect(typeof hello.session_id).toBe('string');
    expect(typeof hello.heartbeat_seconds).toBe('number');
    expect(typeof hello.expires_at).toBe('string');
    expect(hello.limits).toBeTypeOf('object');
    h.session.close();
  });

  it('a ticket is bound to the query only: extra tenant parameters change nothing', async () => {
    // The tenant set comes from the ticket (ADR D4). The server must ignore a client-supplied one;
    // the isolation suite proves that nothing of another tenant arrives.
    const ticket = await mustGetTicket(TOKEN_A!);
    const h = await openSocket({ ticket, query: { tenant_id: 'anything' } });
    expect(h.kind).toBe('open');
    if (h.kind === 'open') h.session.close();
  });

  it.skipIf(!RUN_SLOW)(
    'S1 an expired ticket gets 401 (waits for the ticket lifetime; DWMS_SLOW=1)',
    async () => {
      const ticket = await mustGetTicket(TOKEN_A!);
      await new Promise((r) => setTimeout(r, (LIMITS.ticketTtlSeconds + 2) * 1000));
      const h = await openSocket({ ticket });
      expect(h).toMatchObject({ kind: 'rejected', status: 401 });
    },
    (LIMITS.ticketTtlSeconds + 10) * 1000,
  );
});
