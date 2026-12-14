/**
 * Network mocks for the Feature 41 suites: the Requests REST API (PR #178) and the realtime
 * channel (ADR-0003, PR #287). The mocks behave like a contract-compliant server so the
 * dashboard can be tested before the backend exists.
 */
import type { Page, WebSocketRoute } from '@playwright/test';
import {
  API,
  onPath,
  type QueueItem,
  type ServerMessage,
  type SubscribeMessage,
} from './contract';

/** Serves `GET /v1/api/requests`. `itemsFor(n)` returns the items for the n-th fetch (1-based). */
export async function mockQueue(
  page: Page,
  itemsFor: (fetchNumber: number) => QueueItem[]
): Promise<{ fetchCount: () => number }> {
  let fetches = 0;
  await page.route(onPath(API.requests), async (route) => {
    if (route.request().method() !== 'GET') {
      await route.fallback();
      return;
    }
    fetches += 1;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: itemsFor(fetches) }),
    });
  });
  return { fetchCount: () => fetches };
}

export interface RealtimeMock {
  /** Tickets issued by `POST /api/v1/realtime/tickets`, in order. */
  tickets: string[];
  /** URLs of every WebSocket the page opened, in order. */
  connectionUrls: string[];
  /** Every client-to-server message, parsed, across all connections. */
  clientMessages: Array<Record<string, unknown>>;
  /** `subscribe` messages only. */
  subscriptions: () => SubscribeMessage[];
  /** Sends a message on the most recent connection. */
  send: (message: ServerMessage) => void;
  /** Closes the most recent connection with a WebSocket close code. */
  close: (code: number, reason?: string) => void;
}

/**
 * Mocks the realtime channel. Each connection receives `hello`, and each `subscribe` is
 * answered with `subscribed`, unless `onSubscribe` returns its own reply.
 */
export async function mockRealtime(
  page: Page,
  options: {
    onSubscribe?: (msg: SubscribeMessage, connectionNumber: number) => ServerMessage | undefined;
  } = {}
): Promise<RealtimeMock> {
  const mock: RealtimeMock & { sockets: WebSocketRoute[] } = {
    tickets: [],
    connectionUrls: [],
    clientMessages: [],
    sockets: [],
    subscriptions: () =>
      mock.clientMessages.filter((m) => m.type === 'subscribe') as unknown as SubscribeMessage[],
    send: (message) => mock.sockets.at(-1)?.send(JSON.stringify(message)),
    close: (code, reason = '') => void mock.sockets.at(-1)?.close({ code, reason }),
  };

  await page.route(onPath(API.realtimeTickets), async (route) => {
    const ticket = `ticket-${mock.tickets.length + 1}`;
    mock.tickets.push(ticket);
    await route.fulfill({
      status: 201,
      contentType: 'application/json',
      body: JSON.stringify({ ticket, expires_in: 30 }),
    });
  });

  await page.routeWebSocket(onPath(API.realtimeWs), (ws) => {
    mock.sockets.push(ws);
    mock.connectionUrls.push(ws.url());
    const connectionNumber = mock.sockets.length;

    ws.onMessage((raw) => {
      const msg = JSON.parse(String(raw)) as Record<string, unknown>;
      mock.clientMessages.push(msg);
      if (msg.type === 'subscribe') {
        const sub = msg as unknown as SubscribeMessage;
        const reply = options.onSubscribe?.(sub, connectionNumber) ?? {
          v: 1,
          type: 'subscribed',
          topics: sub.topics,
          replayed: 0,
        };
        ws.send(JSON.stringify(reply));
      }
    });

    ws.send(
      JSON.stringify({
        v: 1,
        type: 'hello',
        session_id: `session-${connectionNumber}`,
        heartbeat_seconds: 25,
        expires_at: '2026-12-07T11:00:00Z',
      })
    );
  });

  return mock;
}
