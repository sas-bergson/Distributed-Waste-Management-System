import { describe, expect, it } from 'vitest';
import { CLOSE, HAS_CREDENTIALS, LIMITS, PROTOCOL_VERSION, TOKEN_A } from './contract';
import { mustGetTicket, mustOpen, openSocket, type Session } from './helpers';

/**
 * Scenarios 6, 12 and 13, plus the message shapes of the protocol page.
 * Needs DWMS_TENANT_A_TOKEN; skipped without it.
 */

async function connect(): Promise<Session> {
  const session = await mustOpen({ ticket: await mustGetTicket(TOKEN_A!) });
  await session.nextOfType('hello', 2000);
  return session;
}

describe.skipIf(!HAS_CREDENTIALS)('protocol (needs DWMS_TENANT_A_TOKEN)', () => {
  it('subscribe to a known topic -> `subscribed` with topics and a replayed count', async () => {
    const s = await connect();
    s.send({ v: PROTOCOL_VERSION, type: 'subscribe', request_id: 'r1', topics: ['waste_reports'] });
    const ack = await s.nextOfType('subscribed');
    expect(ack.topics).toEqual(['waste_reports']);
    expect(ack.replayed).toBe(0);
    s.close();
  });

  it('S6 an unknown topic -> `error` unknown_topic, same request_id, connection stays open', async () => {
    const s = await connect();
    s.send({ v: PROTOCOL_VERSION, type: 'subscribe', request_id: 'r2', topics: ['no_such_topic'] });
    const err = await s.nextOfType('error');
    expect(err.code).toBe('unknown_topic');
    expect(err.request_id).toBe('r2');
    expect(s.isOpen).toBe(true);
    s.close();
  });

  it('unsubscribe confirms the topics it removed', async () => {
    const s = await connect();
    s.send({ v: PROTOCOL_VERSION, type: 'subscribe', request_id: 'r3', topics: ['waste_reports'] });
    await s.nextOfType('subscribed');
    s.send({ v: PROTOCOL_VERSION, type: 'unsubscribe', request_id: 'r4', topics: ['waste_reports'] });
    const ack = await s.nextOfType('unsubscribed');
    expect(ack.topics).toEqual(['waste_reports']);
    s.close();
  });
});

describe.skipIf(!HAS_CREDENTIALS)('S12 bad messages close with 4400', () => {
  it('invalid JSON', async () => {
    const s = await connect();
    s.sendRaw('{ this is not json');
    expect(await s.closed()).toBe(CLOSE.badMessage);
  });

  it('an unknown protocol version', async () => {
    const s = await connect();
    s.send({ v: 99, type: 'subscribe', request_id: 'r', topics: ['waste_reports'] });
    expect(await s.closed()).toBe(CLOSE.badMessage);
  });

  it(`a message above ${LIMITS.maxMessageBytes} bytes`, async () => {
    const s = await connect();
    s.send({
      v: PROTOCOL_VERSION,
      type: 'subscribe',
      request_id: 'r',
      topics: ['waste_reports'],
      padding: 'x'.repeat(LIMITS.maxMessageBytes + 1),
    });
    expect(await s.closed()).toBe(CLOSE.badMessage);
  });

  it('a binary frame', async () => {
    const s = await connect();
    s.sendRaw(Buffer.from([0, 1, 2, 3]), true);
    expect(await s.closed()).toBe(CLOSE.badMessage);
  });
});

describe.skipIf(!HAS_CREDENTIALS)('limits', () => {
  it('S13 the connection above the per-user limit gets 429 before the upgrade', async () => {
    const open: Session[] = [];
    try {
      for (let i = 0; i < LIMITS.maxConnectionsPerUser; i++) {
        open.push(await mustOpen({ ticket: await mustGetTicket(TOKEN_A!) }));
      }
      const excess = await openSocket({ ticket: await mustGetTicket(TOKEN_A!) });
      expect(excess).toMatchObject({ kind: 'rejected', status: 429 });
    } finally {
      open.forEach((s) => s.close());
    }
  });

  it(`more than ${LIMITS.maxMessagesPerSecond} messages in one second -> close 4429`, async () => {
    const s = await connect();
    // Build every frame first, then send them in one synchronous loop: no await, so the whole
    // burst leaves in the same tick and cannot be spread over two seconds on a slow machine.
    const frames = Array.from({ length: LIMITS.maxMessagesPerSecond * 5 }, (_, i) =>
      JSON.stringify({ v: PROTOCOL_VERSION, type: 'subscribe', request_id: `f${i}`, topics: ['waste_reports'] }),
    );
    for (const frame of frames) s.sendRaw(frame);
    expect(await s.closed()).toBe(CLOSE.rateLimited);
  });
});

/**
 * Scenarios that need something the hub's own interface does not provide yet. They are listed
 * here so the gap is visible in the test report instead of in a comment nobody reads.
 */
describe('not yet testable', () => {
  it.todo('S6 `forbidden_topic`: needs a topic that exists but is denied to a role (none is defined yet)');
  it.todo('S7 an event of the user\'s own tenant is delivered with the same event_id and version: needs a development event publisher (protocol page, "Known gaps")');
  it.todo('S10 auth.expiring, then close 4401: needs a token with a short lifetime');
  it.todo('S11 auth.renew with a valid new access token keeps the session: needs a second token');
  it.todo('S14 a client that does not read is closed with 4408 and others are unaffected: needs a publisher that can flood a topic');
  it.todo('S8, S9, S15, S16 replay, retention window, two replicas, deployment: Feature 37 (test/obj3/reconnect)');
});
