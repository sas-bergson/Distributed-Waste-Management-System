/**
 * Shared contract & test fixtures for Feature 41: SPF Queue & Live Status.
 *
 * Derived from:
 * - docs/api/requests.yaml (Feature 30, PR #178): paths, `SpfRequest` schema, snake_case names
 * - docs/realtime/reference/event-protocol.md (Feature 36 DOC, ADR-0003, PR #287): tickets,
 *   message types, event envelope, topics
 * - docs/api/common/tenant-guard.yaml (Feature 17, PR #264): rules G1-G7, isolation case T9
 * - docs/guides/fe-spf-guide.md (Feature 41 DOC, PR #125): queue behaviour and sort order
 * - README.md (Glossary, Map & Color Palette Specification)
 *
 * Every name below follows those contracts. Where a contract does not exist yet, the
 * assumption is marked `PENDING` so it can be corrected in one place.
 */

// ---------------------------------------------------------------------------
// Endpoints
// ---------------------------------------------------------------------------

export const API = {
  /**
   * PR #178: `POST /v1/api/requests` creates a request.
   * `GET /v1/api/requests` (list) is not in #178; it is proposed by 41/IMP (Discussion #300)
   * in docs/api/requests-list.yaml: `{ items, next_cursor }`, scoped to the caller's tenant (G4).
   * The mocks return the queue rows already joined with their location (see `QueueItem`).
   */
  requests: '/v1/api/requests',
  /**
   * ADR-0003 (PR #287): single-use ticket, then the WebSocket upgrade.
   * Note the prefix differs from #178 (`/api/v1/...` vs `/v1/api/...`); raised on PR #231.
   */
  realtimeTickets: '/api/v1/realtime/tickets',
  realtimeWs: '/api/v1/realtime/ws',
} as const;

/** URL matcher for `page.route` / `page.routeWebSocket`: exact path, any host or query. */
export const onPath =
  (path: string) =>
  (url: URL): boolean =>
    url.pathname === path;

// ---------------------------------------------------------------------------
// Tenants (tenant-guard.yaml `TenantId`: opaque string, never chosen by the client)
// ---------------------------------------------------------------------------

export const TENANT_A = 'district-yaounde-01';
export const TENANT_B = 'district-douala-01';

// ---------------------------------------------------------------------------
// SPF requests (requests.yaml `SpfRequest`)
// ---------------------------------------------------------------------------

export type RequestState =
  | 'REQUESTED'
  | 'ASSIGNED'
  | 'IN_PROGRESS'
  | 'COLLECTED'
  | 'REJECTED'
  | 'CANCELLED';

export type Priority = 'LOW' | 'NORMAL' | 'HIGH';

/** Exactly the `SpfRequest` schema of PR #178. */
export interface SpfRequest {
  id: string;
  tenant_id: string;
  location_id: string;
  state: RequestState;
  priority: Priority;
  notes?: string | null;
  requested_by: string;
  version: number;
  created_at: string;
  updated_at: string;
}

/** requests.yaml `CreateRequest`. */
export interface CreateRequest {
  location_id: string;
  priority?: Priority;
  notes?: string;
}

// ---------------------------------------------------------------------------
// Queue rows: an SpfRequest joined with the waste location it targets
// ---------------------------------------------------------------------------

/** Bucket ids of palette.json (PR #243) and the map viewport (PR #153), lowercase. */
export type AmountBucket = 'empty' | 'low' | 'moderate' | 'high' | 'overflow' | 'unknown';

/**
 * A queue row as the dashboard shows it: the request joined client-side with its waste
 * location. `location_description` and `amount_bucket` come from the Locations report
 * (PR #95, `description`, `amount_bucket`); `coordinates` from its latitude/longitude.
 * PENDING: `assigned_provider` and `eta_minutes` belong to Feature 31 (unclaimed).
 */
export interface QueueItem extends SpfRequest {
  location_description: string;
  amount_bucket: AmountBucket;
  coordinates: [number, number]; // [lng, lat]
  assigned_provider?: string;
  eta_minutes?: number;
}

// ---------------------------------------------------------------------------
// Realtime messages (event-protocol.md, protocol version 1)
// ---------------------------------------------------------------------------

export type Topic = 'spf_requests' | 'waste_reports' | `spf_requests/${string}`;

export type EventType =
  | 'request.created'
  | 'request.state_changed'
  | 'waste_report.created'
  | 'waste_report.updated';

export interface EventEnvelope {
  v: 1;
  type: 'event';
  topic: Topic;
  event_id: string;
  stream_id: string;
  event_type: EventType;
  entity_id: string;
  version: number;
  occurred_at: string;
  /** Informational only: the server has already filtered by tenant. */
  tenant_id: string;
  /**
   * Owned by the producing service. PENDING: the #287 example uses `status`; these
   * tests use `state` to match the Requests schema of #178.
   */
  data: Record<string, unknown>;
}

export interface SubscribeMessage {
  v: 1;
  type: 'subscribe';
  request_id: string;
  topics: Topic[];
  resume_from?: string;
}

export type ServerMessage =
  | EventEnvelope
  | { v: 1; type: 'hello'; session_id: string; heartbeat_seconds: number; expires_at: string }
  | { v: 1; type: 'subscribed'; topics: Topic[]; replayed: number }
  | { v: 1; type: 'resync_required'; topic: Topic; reason: string }
  | { v: 1; type: 'error'; code: string; message: string; request_id: string };

let eventCounter = 0;

/** Builds a valid event envelope with a unique `event_id` and increasing `stream_id`. */
export function makeEvent(
  fields: Pick<EventEnvelope, 'topic' | 'event_type' | 'entity_id' | 'version' | 'tenant_id' | 'data'>
): EventEnvelope {
  eventCounter += 1;
  const n = String(eventCounter).padStart(12, '0');
  return {
    v: 1,
    type: 'event',
    event_id: `00000000-0000-4000-8000-${n}`,
    stream_id: `1765526400000-${eventCounter}`,
    occurred_at: new Date(Date.UTC(2026, 11, 7, 10, eventCounter)).toISOString(),
    ...fields,
  };
}

// ---------------------------------------------------------------------------
// Selectors (data-testid contract for 41/IMP)
// ---------------------------------------------------------------------------

export const SELECTORS = {
  queuePanel: '[data-testid="spf-queue-panel"]',
  queueList: '[data-testid="spf-queue-list"]',
  queueRow: (id: string) => `[data-testid="spf-queue-row-${id}"]`,
  queueRows: '[data-testid^="spf-queue-row-"]',
  statusBadge: (id: string) => `[data-testid="spf-status-badge-${id}"]`,
  etaIndicator: (id: string) => `[data-testid="spf-eta-${id}"]`,
  filterTab: (state: 'ALL' | 'REQUESTED' | 'IN_PROGRESS' | 'COLLECTED') =>
    `[data-testid="spf-filter-${state}"]`,
  searchInput: '[data-testid="spf-queue-search"]',
  dispatchButton: (locationId: string) => `[data-testid="spf-dispatch-btn-${locationId}"]`,
  mapMarker: (locationId: string) => `[data-testid="map-marker-${locationId}"]`,
  locationDrawer: '[data-testid="location-detail-drawer"]',
  liveRegion: '[data-testid="spf-live-announcer"][aria-live="polite"]',
  wsStatusIndicator: '[data-testid="ws-connection-status"]',
} as const;

// ---------------------------------------------------------------------------
// Seed data: tenant A only (fictional identifiers)
// ---------------------------------------------------------------------------

const base = { tenant_id: TENANT_A, requested_by: 'user-supervisor-a', notes: null };

export const SEED_QUEUE_TENANT_A: QueueItem[] = [
  {
    ...base,
    id: 'req-101',
    location_id: 'loc-overflow-1',
    state: 'REQUESTED',
    priority: 'HIGH',
    version: 1,
    location_description: 'Bastos Rue 1.750',
    amount_bucket: 'overflow',
    created_at: '2026-12-07T08:00:00Z',
    updated_at: '2026-12-07T08:00:00Z',
    coordinates: [11.5167, 3.8833],
  },
  {
    ...base,
    id: 'req-102',
    location_id: 'loc-high-2',
    state: 'REQUESTED',
    priority: 'NORMAL',
    version: 1,
    location_description: 'Melen Carrefour',
    amount_bucket: 'high',
    created_at: '2026-12-07T09:15:00Z',
    updated_at: '2026-12-07T09:15:00Z',
    coordinates: [11.4981, 3.8614],
  },
  {
    ...base,
    id: 'req-103',
    location_id: 'loc-mod-3',
    state: 'IN_PROGRESS',
    priority: 'NORMAL',
    version: 3,
    location_description: 'Nlongkak Marche',
    amount_bucket: 'moderate',
    assigned_provider: 'SPF-Unit-04',
    eta_minutes: 14,
    created_at: '2026-12-07T07:30:00Z',
    updated_at: '2026-12-07T09:30:00Z',
    coordinates: [11.5212, 3.8791],
  },
  {
    ...base,
    id: 'req-104',
    location_id: 'loc-empty-4',
    state: 'COLLECTED',
    priority: 'LOW',
    version: 4,
    location_description: 'Etoa-Meki',
    amount_bucket: 'empty',
    assigned_provider: 'SPF-Unit-02',
    created_at: '2026-12-07T06:00:00Z',
    updated_at: '2026-12-07T07:05:00Z',
    coordinates: [11.5305, 3.8742],
  },
];
