import { config } from '../lib/env';
import { staleAfterMs, type BucketId } from '../palette';
import { mockViewport } from './mock';

/** The visible box of the map, in degrees (SRID 4326). */
export interface Bounds {
  west: number;
  south: number;
  east: number;
  north: number;
  zoom: number;
}

export interface WasteLocation {
  id: string;
  lng: number;
  lat: number;
  bucket: BucketId;
  wasteType: string | null;
  road: string | null;
  reportedAt: number | null;
}

export interface Viewport {
  locations: WasteLocation[];
  /** True when the map service returned only part of the locations (`X-Truncated`). */
  truncated: boolean;
}

/** A failed call to GET /v1/viewport. `status` is 0 when the network failed. */
export class ViewportError extends Error {
  constructor(readonly status: number) {
    super(`GET /v1/viewport failed (${status || 'network'})`);
  }
}

const text = (v: unknown): string | null => (typeof v === 'string' && v ? v : null);
const number = (v: unknown): number | null =>
  typeof v === 'number' && Number.isFinite(v) ? v : null;
const BUCKETS = new Set(['empty', 'low', 'moderate', 'high', 'overflow']);

/**
 * Reads the GeoJSON of GET /v1/viewport (Feature 24, PR #153). A location whose last report is
 * older than the palette TTL, or has no date, is shown as `unknown`. Invalid features are skipped.
 */
export function toLocations(geojson: unknown, now = Date.now()): WasteLocation[] {
  const features = (geojson as { features?: unknown[] } | null)?.features ?? [];
  return features.flatMap((f) => {
    const { geometry, properties: p } = (f ?? {}) as {
      geometry?: { coordinates?: unknown[] };
      properties?: Record<string, unknown>;
    };
    const lng = number(geometry?.coordinates?.[0]);
    const lat = number(geometry?.coordinates?.[1]);
    const id = text(p?.id);
    if (!id || lng === null || lat === null) return [];
    const parsed = typeof p?.reported_at === 'string' ? Date.parse(p.reported_at) : NaN;
    const reportedAt = Number.isNaN(parsed) ? null : parsed;
    const bucket = String(p?.amount_bucket ?? '').toLowerCase();
    const stale = reportedAt === null || now - reportedAt > staleAfterMs;
    return [
      {
        id,
        lng,
        lat,
        bucket: !stale && BUCKETS.has(bucket) ? (bucket as BucketId) : 'unknown',
        wasteType: text(p?.waste_type),
        road: text(p?.road_condition),
        reportedAt,
      },
    ];
  });
}

export function viewportUrl(b: Bounds): string {
  const query = new URLSearchParams({
    min_lon: String(b.west),
    min_lat: String(b.south),
    max_lon: String(b.east),
    max_lat: String(b.north),
    zoom: String(b.zoom),
  });
  return `${config.apiBase}/v1/viewport?${query}`;
}

export async function fetchViewport(b: Bounds, signal?: AbortSignal): Promise<Viewport> {
  if (config.useMock) return { locations: toLocations(mockViewport(b)), truncated: false };
  let res: Response;
  try {
    res = await fetch(viewportUrl(b), {
      signal,
      credentials: 'include',
      headers: { Accept: 'application/geo+json, application/json' },
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ViewportError(0);
  }
  if (!res.ok) throw new ViewportError(res.status);
  return {
    locations: toLocations(await res.json()),
    truncated: res.headers.get('X-Truncated') === 'true',
  };
}
