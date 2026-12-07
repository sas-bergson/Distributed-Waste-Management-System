/**
 * Shared contract & test fixtures for Feature 41: SPF Queue & Live Status.
 *
 * Derived from:
 * - docs/guides/fe-spf-guide.md (Feature 41 DOC, PR #125)
 * - docs/api/realtime.yaml (Feature 36 WebSocket Hub, PR #193)
 * - README.md (Project Objectives, Glossary, Map & Color Palette Specification)
 */

export type SpfRequestStatus =
  | 'REQUESTED'
  | 'ASSIGNED'
  | 'IN_PROGRESS'
  | 'COLLECTED'
  | 'REJECTED'
  | 'CANCELLED';

export type AmountBucket =
  | 'EMPTY'
  | 'LOW'
  | 'MODERATE'
  | 'HIGH'
  | 'OVERFLOW'
  | 'STALE';

export interface SpfRequestItem {
  id: string;
  locationId: string;
  districtId: string;
  zoneLabel: string;
  amountBucket: AmountBucket;
  status: SpfRequestStatus;
  assignedProvider?: string;
  etaMinutes?: number;
  createdAt: string;
  updatedAt: string;
  coordinates: [number, number]; // [lng, lat]
}

export interface SpfStatusEvent {
  type: 'spf.request.created' | 'spf.request.updated' | 'spf.request.collected';
  payload: SpfRequestItem;
}

export const SELECTORS = {
  queuePanel: '[data-testid="spf-queue-panel"]',
  queueList: '[data-testid="spf-queue-list"]',
  queueRow: (id: string) => `[data-testid="spf-queue-row-${id}"]`,
  queueRows: '[data-testid^="spf-queue-row-"]',
  statusBadge: (id: string) => `[data-testid="spf-status-badge-${id}"]`,
  etaIndicator: (id: string) => `[data-testid="spf-eta-${id}"]`,
  filterTab: (status: 'ALL' | 'REQUESTED' | 'IN_PROGRESS' | 'COLLECTED') =>
    `[data-testid="spf-filter-${status}"]`,
  searchInput: '[data-testid="spf-queue-search"]',
  dispatchButton: (locationId: string) =>
    `[data-testid="spf-dispatch-btn-${locationId}"]`,
  mapMarker: (locationId: string) => `[data-testid="map-marker-${locationId}"]`,
  locationDrawer: '[data-testid="location-detail-drawer"]',
  liveRegion: '[data-testid="spf-live-announcer"][aria-live="polite"]',
  wsStatusIndicator: '[data-testid="ws-connection-status"]',
} as const;

export const SEED_REQUESTS_DISTRICT_A: SpfRequestItem[] = [
  {
    id: 'req-101',
    locationId: 'loc-overflow-1',
    districtId: 'district-yaounde-1',
    zoneLabel: 'Bastos Rue 1.750',
    amountBucket: 'OVERFLOW',
    status: 'REQUESTED',
    createdAt: '2026-12-07T08:00:00Z',
    updatedAt: '2026-12-07T08:00:00Z',
    coordinates: [11.5167, 3.8833],
  },
  {
    id: 'req-102',
    locationId: 'loc-high-2',
    districtId: 'district-yaounde-1',
    zoneLabel: 'Melen Carrefour',
    amountBucket: 'HIGH',
    status: 'REQUESTED',
    createdAt: '2026-12-07T09:15:00Z',
    updatedAt: '2026-12-07T09:15:00Z',
    coordinates: [11.4981, 3.8614],
  },
  {
    id: 'req-103',
    locationId: 'loc-mod-3',
    districtId: 'district-yaounde-1',
    zoneLabel: 'Nlongkak Marche',
    amountBucket: 'MODERATE',
    status: 'IN_PROGRESS',
    assignedProvider: 'HYSACAM-Unit-04',
    etaMinutes: 14,
    createdAt: '2026-12-07T07:30:00Z',
    updatedAt: '2026-12-07T09:30:00Z',
    coordinates: [11.5212, 3.8791],
  },
  {
    id: 'req-104',
    locationId: 'loc-empty-4',
    districtId: 'district-yaounde-1',
    zoneLabel: 'Etoa-Meki',
    amountBucket: 'EMPTY',
    status: 'COLLECTED',
    assignedProvider: 'HYSACAM-Unit-02',
    createdAt: '2026-12-07T06:00:00Z',
    updatedAt: '2026-12-07T07:05:00Z',
    coordinates: [11.5305, 3.8742],
  },
];
