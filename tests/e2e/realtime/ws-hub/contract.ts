/**
 * Contract constants for the Feature 36 (WebSocket hub) black-box suite.
 *
 * Every value is taken from the protocol page and nowhere else:
 *   docs/realtime/reference/event-protocol.md  (ADR-0003, PR #287)
 * Where the page itself is provisional the constant says so, so that a change of the
 * contract is a one-place edit here.
 */

declare const process: { env: Record<string, string | undefined> };

// ---------------------------------------------------------------------------
// Where the stack runs
// ---------------------------------------------------------------------------

/** Public entry point. Tickets and the WebSocket are reached through the gateway (ADR D2). */
export const GATEWAY_URL = process.env.DWMS_GATEWAY_URL ?? 'http://localhost:8080';

/**
 * Direct address of the `realtime` service, used only for `/healthz`, which is not routed
 * through the gateway. `.env.example`: REALTIME_SERVICE_URL=http://realtime:8004.
 */
export const REALTIME_URL = process.env.DWMS_REALTIME_URL ?? 'http://localhost:8004';

/** Access tokens of a user in each tenant. Never committed; supplied by the environment. */
export const TOKEN_A = process.env.DWMS_TENANT_A_TOKEN;
export const TOKEN_B = process.env.DWMS_TENANT_B_TOKEN;

/**
 * A waste location of tenant B with no active request, to create a real request in tenant B
 * (a location may hold one active request, PR #178). Same variable as the Feature 41 suite.
 */
export const LOCATION_B = process.env.DWMS_TENANT_B_LOCATION_ID;

/** Opaque tenant ids (tenant-guard.yaml `TenantId`). Used only to try to name another tenant. */
export const TENANT_B_ID = process.env.DWMS_TENANT_B_ID ?? 'district-douala-01';

/** True when the credentialed suites can run. */
export const HAS_CREDENTIALS = Boolean(TOKEN_A);
export const HAS_TWO_TENANTS = Boolean(TOKEN_A && TOKEN_B);
/** True when a real request can be created in tenant B. */
export const CAN_CREATE_B_REQUEST = Boolean(TOKEN_A && TOKEN_B && LOCATION_B);

/** Slow cases (waiting for a ticket to expire) run only when asked for. */
export const RUN_SLOW = process.env.DWMS_SLOW === '1';

// ---------------------------------------------------------------------------
// Endpoints (protocol page, "Endpoints")
// ---------------------------------------------------------------------------

/**
 * PENDING: the public prefix is not settled. The protocol page and PR #287 use `/api/v1`;
 * PR #178 and PR #264 use `/v1/api`. Change `PREFIX` only.
 */
const PREFIX = '/api/v1';

export const PATHS = {
  tickets: `${PREFIX}/realtime/tickets`,
  ws: `${PREFIX}/realtime/ws`,
  health: '/healthz',
  ready: '/readyz',
  /** Requests API (PR #178). Its prefix is `/v1/api`, unlike the realtime paths above. */
  requests: '/v1/api/requests',
} as const;

// ---------------------------------------------------------------------------
// Close codes (protocol page, "Close codes")
// ---------------------------------------------------------------------------

export const CLOSE = {
  normal: 1000,
  goingAway: 1001,
  tryAgainLater: 1013,
  badMessage: 4400,
  unauthenticated: 4401,
  forbidden: 4403,
  slowConsumer: 4408,
  rateLimited: 4429,
} as const;

// ---------------------------------------------------------------------------
// Provisional limits (protocol page, "Configuration"; unmeasured defaults)
// ---------------------------------------------------------------------------

export const LIMITS = {
  ticketTtlSeconds: 30,
  maxConnectionsPerUser: 5,
  maxMessageBytes: 4096,
  maxMessagesPerSecond: 20,
} as const;

/** Protocol version carried by every message. */
export const PROTOCOL_VERSION = 1;

/** `hello` must arrive within this delay after the upgrade (scenario 4). */
export const HELLO_WITHIN_MS = 1000;
