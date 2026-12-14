/**
 * Shared contract and fixtures for Feature 40: map view and filters.
 *
 * Derived from:
 * - docs/api/map.openapi.yaml (Feature 24 viewport endpoint, PR #153)
 * - services/map/style/palette.json v2.0.0 (Feature 25, PR #243)
 *
 * Where no contract exists yet, the assumption is marked `PENDING` so it can be
 * corrected in one place.
 */

export const API = {
  /** PR #153. PENDING: the gateway prefix; tests match the path on any host. */
  viewport: '/v1/viewport',
} as const;

/** PENDING: no route is specified; the map is taken to be the main view. */
export const ROUTES = { map: '/' } as const;

export const onPath =
  (path: string) =>
  (url: URL): boolean =>
    url.pathname === path;

// ---------------------------------------------------------------------------
// Palette v2.0.0 (#243). Copied because palette.json is not on main yet.
// ---------------------------------------------------------------------------

export const BUCKETS = [
  { id: 'empty', fill: '#2E7D32', glyph: 'circle' },
  { id: 'low', fill: '#F9A825', glyph: 'triangle' },
  { id: 'moderate', fill: '#EF6C00', glyph: 'square' },
  { id: 'high', fill: '#C62828', glyph: 'diamond' },
  { id: 'overflow', fill: '#6A1B9A', glyph: 'hexagon' },
  { id: 'unknown', fill: '#9E9E9E', glyph: 'circle-hollow' },
] as const;

export const ROADS = [
  { id: 'good', stroke: '#1B5E20', pattern: 'solid' },
  { id: 'degraded', stroke: '#C86A00', pattern: 'dashed' },
  { id: 'unpaved', stroke: '#6D4C41', pattern: 'dotted' },
  { id: 'impassable', stroke: '#B71C1C', pattern: 'cross-hatch' },
] as const;

/** A report older than this is `unknown` (palette `staleness.ttl_hours`). */
export const TTL_HOURS = 168;

export type Bucket = (typeof BUCKETS)[number]['id'];
export type RoadCondition = (typeof ROADS)[number]['id'];

// ---------------------------------------------------------------------------
// Viewport response (#153)
// ---------------------------------------------------------------------------

export interface WasteFeature {
  type: 'Feature';
  geometry: { type: 'Point'; coordinates: [number, number] }; // [lon, lat]
  properties: {
    id: string;
    amount_bucket: Bucket;
    waste_type: string;
    road_condition: RoadCondition;
    reported_at: string;
  };
}

/** The browser clock is fixed to this, so staleness does not depend on the run date. */
export const NOW = new Date('2026-12-14T09:00:00Z');

const hoursAgo = (hours: number): string =>
  new Date(NOW.getTime() - hours * 3_600_000).toISOString();

function feature(
  id: string,
  amount_bucket: Bucket,
  road_condition: RoadCondition,
  coordinates: [number, number],
  ageHours = 1
): WasteFeature {
  return {
    type: 'Feature',
    geometry: { type: 'Point', coordinates },
    properties: {
      id,
      amount_bucket,
      road_condition,
      waste_type: 'mixed',
      reported_at: hoursAgo(ageHours),
    },
  };
}

/** One fresh location per bucket (fictional, around Yaounde). */
export const FEATURES: WasteFeature[] = [
  feature('loc-empty', 'empty', 'good', [11.501, 3.861]),
  feature('loc-low', 'low', 'good', [11.509, 3.866]),
  feature('loc-moderate', 'moderate', 'degraded', [11.517, 3.871]),
  feature('loc-high', 'high', 'unpaved', [11.525, 3.876]),
  feature('loc-overflow', 'overflow', 'impassable', [11.533, 3.881]),
  feature('loc-unknown', 'unknown', 'good', [11.505, 3.878]),
];

/** Says `high`, but the report is older than the TTL. */
export const STALE_FEATURE = feature('loc-stale', 'high', 'good', [11.52, 3.864], TTL_HOURS + 24);

// ---------------------------------------------------------------------------
// Selectors: data-testid contract for 40/IMP (PENDING their agreement).
// Marker and drawer ids are the same as in the Feature 41 suite (PR #231).
// A WebGL canvas cannot be inspected, so each marker must be a DOM element
// carrying data-bucket, data-glyph and data-fill.
// ---------------------------------------------------------------------------

export const SELECTORS = {
  map: '[data-testid="map-canvas"]',
  marker: (id: string) => `[data-testid="map-marker-${id}"]`,
  markers: '[data-testid^="map-marker-"]',
  drawer: '[data-testid="location-detail-drawer"]',
  legend: '[data-testid="map-legend"]',
  legendBucket: (id: Bucket) => `[data-testid="legend-bucket-${id}"]`,
  legendRoad: (id: RoadCondition) => `[data-testid="legend-road-${id}"]`,
  /** Checkboxes, all checked by default. */
  bucketFilter: (id: Bucket) => `[data-testid="map-filter-bucket-${id}"]`,
  roadFilter: (id: RoadCondition) => `[data-testid="map-filter-road-${id}"]`,
  clearFilters: '[data-testid="map-filter-clear"]',
  empty: '[data-testid="map-empty"]',
  error: '[data-testid="map-error"]',
  retry: '[data-testid="map-retry"]',
} as const;
