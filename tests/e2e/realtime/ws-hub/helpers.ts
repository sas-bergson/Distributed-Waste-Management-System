import { randomBytes, randomUUID } from 'node:crypto';
import WebSocket from 'ws';
import { GATEWAY_URL, PATHS } from './contract';

// ---------------------------------------------------------------------------
// Tickets
// ---------------------------------------------------------------------------

export interface TicketResponse {
  status: number;
  body: { ticket?: string; expires_in?: number } | null;
}

/** `POST /api/v1/realtime/tickets`. Pass `undefined` to send no Authorization header. */
export async function requestTicket(accessToken: string | undefined): Promise<TicketResponse> {
  const headers: Record<string, string> = {};
  if (accessToken !== undefined) headers.Authorization = `Bearer ${accessToken}`;
  const res = await fetch(`${GATEWAY_URL}${PATHS.tickets}`, { method: 'POST', headers });
  let body: TicketResponse['body'] = null;
  try {
    body = (await res.json()) as TicketResponse['body'];
  } catch {
    /* an error response may have no JSON body */
  }
  return { status: res.status, body };
}

/** A ticket that must succeed, or the test fails with a clear message. */
export async function mustGetTicket(accessToken: string): Promise<string> {
  const { status, body } = await requestTicket(accessToken);
  if (status !== 201 || !body?.ticket) {
    throw new Error(`expected 201 with a ticket from ${PATHS.tickets}, got ${status}`);
  }
  return body.ticket;
}

/** `POST /v1/api/requests` (PR #178): creates an SPF request in the caller's tenant. */
export async function createRequestAs(
  accessToken: string,
  locationId: string,
): Promise<{ id: string }> {
  const res = await fetch(`${GATEWAY_URL}${PATHS.requests}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ location_id: locationId }),
  });
  if (res.status !== 201) throw new Error(`expected 201 creating a request, got ${res.status}`);
  return (await res.json()) as { id: string };
}

/** A well-formed ticket value that was never issued (256 random bits, base64url). */
export const unknownTicket = (): string => randomBytes(32).toString('base64url');

export const randomId = (): string => randomUUID();

// ---------------------------------------------------------------------------
// Opening a socket
// ---------------------------------------------------------------------------

function wsBase(): string {
  return GATEWAY_URL.replace(/^http/, 'ws');
}

export type Handshake =
  | { kind: 'open'; session: Session }
  /** The server answered the HTTP upgrade request with a status other than 101. */
  | { kind: 'rejected'; status: number }
  /** No HTTP answer at all (connection refused, reset, timeout). */
  | { kind: 'unreachable'; error: string };

export interface OpenOptions {
  /** Raw query string value; use `undefined` to omit the parameter. */
  ticket?: string;
  origin?: string;
  /** Extra query parameters, for example to check that the server ignores them. */
  query?: Record<string, string>;
}

export function openSocket(opts: OpenOptions = {}): Promise<Handshake> {
  const params = new URLSearchParams(opts.query ?? {});
  if (opts.ticket !== undefined) params.set('ticket', opts.ticket);
  const qs = params.toString();
  const url = `${wsBase()}${PATHS.ws}${qs ? `?${qs}` : ''}`;
  const ws = new WebSocket(url, { origin: opts.origin, handshakeTimeout: 5000 });
  // Install the frame listener before the upgrade completes: `hello` can arrive immediately.
  const session = new Session(ws);

  return new Promise<Handshake>((resolve) => {
    ws.once('open', () => resolve({ kind: 'open', session }));
    ws.once('unexpected-response', (_req, res) => {
      res.resume();
      resolve({ kind: 'rejected', status: res.statusCode ?? 0 });
    });
    ws.once('error', (err) => resolve({ kind: 'unreachable', error: err.message }));
  });
}

/** Opens a socket and fails the test with a precise message unless it upgrades. */
export async function mustOpen(opts: OpenOptions): Promise<Session> {
  const h = await openSocket(opts);
  if (h.kind === 'open') return h.session;
  throw new Error(
    h.kind === 'rejected'
      ? `expected 101 on ${PATHS.ws}, got HTTP ${h.status}`
      : `hub not reachable at ${GATEWAY_URL}${PATHS.ws}: ${h.error}`,
  );
}

// ---------------------------------------------------------------------------
// A session: received messages and the close code
// ---------------------------------------------------------------------------

export interface Message {
  type: string;
  [key: string]: unknown;
}

export class Session {
  readonly received: Message[] = [];
  private waiters: Array<() => void> = [];
  private closeInfo: { code: number; reason: string } | null = null;

  constructor(readonly ws: WebSocket) {
    ws.on('message', (data, isBinary) => {
      if (isBinary) return;
      try {
        this.received.push(JSON.parse(data.toString()) as Message);
      } catch {
        /* a non-JSON frame from the server is itself a contract violation; ignore here */
      }
      this.wake();
    });
    ws.on('close', (code, reason) => {
      this.closeInfo = { code, reason: reason.toString() };
      this.wake();
    });
    // Errors surface through `close`; an unhandled 'error' would crash the runner.
    ws.on('error', () => undefined);
  }

  private wake(): void {
    const ws = this.waiters;
    this.waiters = [];
    ws.forEach((w) => w());
  }

  private wait(ms: number): Promise<void> {
    return new Promise((resolve) => {
      const t = setTimeout(resolve, ms);
      this.waiters.push(() => {
        clearTimeout(t);
        resolve();
      });
    });
  }

  /** Next message (already received or not) matching `match`; rejects after `timeoutMs`. */
  async next(match: (m: Message) => boolean, timeoutMs = 2000, from = 0): Promise<Message> {
    const deadline = Date.now() + timeoutMs;
    for (;;) {
      const hit = this.received.slice(from).find(match);
      if (hit) return hit;
      const left = deadline - Date.now();
      if (left <= 0 || this.closeInfo) {
        throw new Error(
          `no matching message within ${timeoutMs} ms` +
            (this.closeInfo ? ` (connection closed with ${this.closeInfo.code})` : '') +
            `; received types: [${this.received.map((m) => m.type).join(', ')}]`,
        );
      }
      await this.wait(left);
    }
  }

  nextOfType(type: string, timeoutMs?: number): Promise<Message> {
    return this.next((m) => m.type === type, timeoutMs);
  }

  /** The close code, waiting up to `timeoutMs` for the server to close. */
  async closed(timeoutMs = 3000): Promise<number> {
    const deadline = Date.now() + timeoutMs;
    while (!this.closeInfo) {
      const left = deadline - Date.now();
      if (left <= 0) throw new Error(`connection still open after ${timeoutMs} ms`);
      await this.wait(left);
    }
    return this.closeInfo.code;
  }

  /** True if no message of this type arrives during `ms`. Use with a positive control. */
  async silentFor(ms: number, match: (m: Message) => boolean): Promise<boolean> {
    const from = this.received.length;
    await this.wait(ms);
    return !this.received.slice(from).some(match);
  }

  get isOpen(): boolean {
    return this.closeInfo === null && this.ws.readyState === WebSocket.OPEN;
  }

  send(message: object): void {
    this.ws.send(JSON.stringify(message));
  }

  sendRaw(data: string | Buffer, binary = false): void {
    this.ws.send(data, { binary });
  }

  close(): void {
    if (this.ws.readyState === WebSocket.OPEN) this.ws.close(1000);
  }
}
