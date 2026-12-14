import { describe, expect, it } from 'vitest';
import {
  CAN_CREATE_B_REQUEST,
  CLOSE,
  HAS_CREDENTIALS,
  HAS_TWO_TENANTS,
  PROTOCOL_VERSION,
  LOCATION_B,
  TENANT_B_ID,
  TOKEN_A,
  TOKEN_B,
} from './contract';
import { createRequestAs, mustGetTicket, mustOpen, randomId, type Message, type Session } from './helpers';

/**
 * Scenarios 5 and 6, and case T9 of the tenant guard (PR #264): a user of tenant A must not
 * learn anything about tenant B through the socket.
 *
 * What the server answers is specified, so these tests can already be written. They need a
 * running hub and an access token for tenant A. The two-tenant cases also need tenant B's token.
 */

async function connectAs(token: string): Promise<Session> {
  const session = await mustOpen({ ticket: await mustGetTicket(token) });
  await session.nextOfType('hello', 2000);
  return session;
}

describe.skipIf(!HAS_CREDENTIALS)('tenant isolation (needs DWMS_TENANT_A_TOKEN)', () => {
  it('T9 (control) a request topic that does not exist answers unknown_topic', async () => {
    const s = await connectAs(TOKEN_A!);
    s.send({
      v: PROTOCOL_VERSION,
      type: 'subscribe',
      request_id: 't9',
      topics: [`spf_requests/${randomId()}`],
    });
    const err = await s.nextOfType('error');
    // `unknown_topic`, not `forbidden_topic`: the second would confirm that the id exists.
    expect(err.code).toBe('unknown_topic');
    expect(s.received.some((m) => m.type === 'subscribed')).toBe(false);
    s.close();
  });

  it('a client cannot name a tenant in a topic', async () => {
    const s = await connectAs(TOKEN_A!);
    s.send({
      v: PROTOCOL_VERSION,
      type: 'subscribe',
      request_id: 'named',
      topics: [`tenant:${TENANT_B_ID}:waste_reports`, `${TENANT_B_ID}/waste_reports`],
    });
    const err = await s.nextOfType('error');
    expect(['forbidden_topic', 'unknown_topic']).toContain(err.code);
    expect(s.received.some((m) => m.type === 'subscribed')).toBe(false);
    s.close();
  });

  it('a tenant field inside `subscribe` is not accepted as a way to widen the view', async () => {
    const s = await connectAs(TOKEN_A!);
    s.send({
      v: PROTOCOL_VERSION,
      type: 'subscribe',
      request_id: 'widen',
      topics: ['waste_reports'],
      tenant_id: TENANT_B_ID,
      tenants: [TENANT_B_ID],
    });
    // Either the field is ignored (subscribed, own tenant only) or the message is refused.
    // What must not happen is a `subscribed` that mentions tenant B.
    const reply = await s.next((m) => m.type === 'subscribed' || m.type === 'error');
    expect(JSON.stringify(reply)).not.toContain(TENANT_B_ID);
    if (!s.isOpen) expect(await s.closed()).toBe(CLOSE.badMessage);
    s.close();
  });

  it('`hello` does not reveal other tenants', async () => {
    const ticket = await mustGetTicket(TOKEN_A!);
    const s = await mustOpen({ ticket });
    const hello = await s.nextOfType('hello', 2000);
    expect(JSON.stringify(hello)).not.toContain(TENANT_B_ID);
    s.close();
  });
});

describe.skipIf(!HAS_TWO_TENANTS)('two tenants (needs DWMS_TENANT_A_TOKEN and DWMS_TENANT_B_TOKEN)', () => {
  it('both tenants can connect at the same time and each gets its own `hello`', async () => {
    const [a, b] = await Promise.all([connectAs(TOKEN_A!), connectAs(TOKEN_B!)]);
    const [helloA, helloB] = [
      a.received.find((m) => m.type === 'hello'),
      b.received.find((m) => m.type === 'hello'),
    ];
    expect(helloA?.session_id).toBeTruthy();
    expect(helloB?.session_id).toBeTruthy();
    expect(helloA?.session_id).not.toBe(helloB?.session_id);
    a.close();
    b.close();
  });
});

describe.skipIf(!CAN_CREATE_B_REQUEST)(
  'T9 against a real request of tenant B (needs both tokens and DWMS_TENANT_B_LOCATION_ID)',
  () => {
    /** The reply without the fields that legitimately differ between two subscriptions. */
    const comparable = ({ request_id: _r, ...rest }: Message) => rest;

    it('A subscribing to the topic of a request that exists in B gets the same reply as for an id that does not exist', async () => {
      // Created once per run: a location holds one active request (PR #178), so re-running on
      // the same data gets 409; use a freshly seeded stack.
      const foreign = await createRequestAs(TOKEN_B!, LOCATION_B!);
      const s = await connectAs(TOKEN_A!);

      s.send({ v: PROTOCOL_VERSION, type: 'subscribe', request_id: 'real', topics: [`spf_requests/${foreign.id}`] });
      const real = await s.next((m) => m.type === 'error' && m.request_id === 'real');
      s.send({ v: PROTOCOL_VERSION, type: 'subscribe', request_id: 'fake', topics: [`spf_requests/${randomId()}`] });
      const fake = await s.next((m) => m.type === 'error' && m.request_id === 'fake');

      expect(real.code).toBe('unknown_topic');
      // Field for field: nothing in the answer may tell the two cases apart.
      expect(comparable(real)).toEqual(comparable(fake));
      expect(s.received.some((m) => m.type === 'subscribed')).toBe(false);
      s.close();
    });
  },
);

describe('not yet testable', () => {
  it.todo(
    'S5 an event for tenant B is never delivered to a tenant A socket, with a positive control ' +
      'for tenant A: needs a development event publisher (protocol page, "Known gaps")',
  );
});
