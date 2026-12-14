/**
 * Feature 41: tenant isolation of live updates, asserted on the delivery side.
 *
 * Another tenant's events must never reach the browser. Filtering them in the dashboard is
 * not isolation, so these tests run against a real stack (gateway + requests + realtime) and
 * record every frame the browser receives.
 *
 * Covers tenant-guard.yaml case T9 (rule G6) and event-protocol.md scenarios 5 and 6.
 * Skipped unless the stack is configured (see README.md, "Live isolation tests").
 */
import { test, expect, type APIRequestContext, type Page } from '@playwright/test';
import { API, type SpfRequest } from './contract';

declare const process: { env: Record<string, string | undefined> };

const env = {
  gateway: process.env.DWMS_GATEWAY_URL, // e.g. http://localhost:8080
  tokenA: process.env.DWMS_TENANT_A_TOKEN, // supervisor of tenant A
  tokenB: process.env.DWMS_TENANT_B_TOKEN, // supervisor of tenant B
  locationA: process.env.DWMS_TENANT_A_LOCATION_ID, // waste location in A, no active request
  locationB: process.env.DWMS_TENANT_B_LOCATION_ID, // waste location in B, no active request
};
const configured = Object.values(env).every(Boolean);

/** How long to listen for a frame that must not arrive. */
const QUIET_PERIOD_MS = 3_000;

async function ticketFor(request: APIRequestContext, token: string): Promise<string> {
  const res = await request.post(`${env.gateway}${API.realtimeTickets}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(res.status(), 'ticket request').toBe(201);
  return ((await res.json()) as { ticket: string }).ticket;
}

async function createRequest(
  request: APIRequestContext,
  token: string,
  locationId: string
): Promise<SpfRequest> {
  const res = await request.post(`${env.gateway}${API.requests}`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { location_id: locationId },
  });
  expect(res.status(), `create request for ${locationId}`).toBe(201);
  return (await res.json()) as SpfRequest;
}

/** Opens a WebSocket inside the browser and records every frame it receives. */
async function openBrowserSocket(page: Page, ticket: string, topics: string[]): Promise<void> {
  const wsUrl = new URL(API.realtimeWs, env.gateway);
  wsUrl.protocol = wsUrl.protocol === 'https:' ? 'wss:' : 'ws:';
  wsUrl.searchParams.set('ticket', ticket);

  await page.evaluate(
    ({ url, topics }) =>
      new Promise<void>((resolve, reject) => {
        const w = window as unknown as { __frames: unknown[] };
        w.__frames = [];
        const ws = new WebSocket(url);
        ws.onerror = () => reject(new Error('WebSocket failed to open'));
        ws.onmessage = (e) => {
          const msg = JSON.parse(String(e.data));
          w.__frames.push(msg);
          if (msg.type === 'hello') {
            ws.send(JSON.stringify({ v: 1, type: 'subscribe', request_id: 'iso-1', topics }));
          }
          if (msg.type === 'subscribed') resolve();
        };
        (window as unknown as { __ws: WebSocket }).__ws = ws;
      }),
    { url: wsUrl.toString(), topics }
  );
}

/** Created once (a location may hold only one active request, #178) and shared. */
let foreign: SpfRequest | undefined;
const foreignRequest = async (request: APIRequestContext): Promise<SpfRequest> =>
  (foreign ??= await createRequest(request, env.tokenB!, env.locationB!));

const frames = (page: Page) =>
  page.evaluate(() => (window as unknown as { __frames: Array<Record<string, unknown>> }).__frames);

test.describe('Feature 41: other tenants\' events never reach the browser (T9)', () => {
  test.skip(!configured, 'Needs a running stack: set the DWMS_* variables listed in README.md.');
  test.describe.configure({ mode: 'serial' });

  test.beforeEach(async ({ page }) => {
    // Load the dashboard first so the socket opens from an allowed Origin.
    await page.goto('/');
  });

  test('an event for tenant B is not delivered to a tenant A socket', async ({ page, request }) => {
    await openBrowserSocket(page, await ticketFor(request, env.tokenA!), ['spf_requests']);

    const foreign = await foreignRequest(request);
    // Control: a change in tenant A must arrive, so silence below is meaningful.
    const own = await createRequest(request, env.tokenA!, env.locationA!);

    await expect
      .poll(async () => (await frames(page)).some((f) => f.entity_id === own.id), {
        message: 'tenant A should receive its own request.created event',
      })
      .toBe(true);
    await page.waitForTimeout(QUIET_PERIOD_MS);

    const received = await frames(page);
    const leaked = received.filter(
      (f) => f.entity_id === foreign.id || f.tenant_id === foreign.tenant_id
    );
    expect(leaked, 'frames from tenant B delivered to tenant A').toEqual([]);
  });

  test('subscribing to a tenant B request topic is refused', async ({ page, request }) => {
    const foreign = await foreignRequest(request);
    await openBrowserSocket(page, await ticketFor(request, env.tokenA!), ['spf_requests']);

    await page.evaluate((topic) => {
      const ws = (window as unknown as { __ws: WebSocket }).__ws;
      ws.send(JSON.stringify({ v: 1, type: 'subscribe', request_id: 'iso-2', topics: [topic] }));
    }, `spf_requests/${foreign.id}`);

    await expect
      .poll(async () => (await frames(page)).find((f) => f.request_id === 'iso-2'), {
        message: 'expected an error reply to the cross-tenant subscribe',
      })
      .toMatchObject({
        type: 'error',
        // For an id-scoped topic the server answers `unknown_topic` whether the id is missing
        // or belongs to another tenant, so the reply does not reveal that B's request exists
        // (protocol page, PR #287, confirmed by 36/DOC on PR #231).
        code: 'unknown_topic',
      });

    const received = await frames(page);
    expect(received.filter((f) => f.type === 'subscribed' && JSON.stringify(f).includes(foreign.id))).toEqual([]);
    expect(received.filter((f) => f.entity_id === foreign.id)).toEqual([]);
  });
});
