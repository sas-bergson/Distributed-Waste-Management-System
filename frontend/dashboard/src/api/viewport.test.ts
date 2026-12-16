import { afterEach, expect, it, vi } from 'vitest';
import { mockViewport } from './mock';
import { fetchViewport, toLocations, viewportUrl, ViewportError } from './viewport';

const HOUR = 3600e3;
const now = Date.parse('2026-12-14T12:00:00Z');
const feature = (props: Record<string, unknown>, coordinates: unknown = [11.5, 3.86]) => ({
  type: 'Feature',
  geometry: { type: 'Point', coordinates },
  properties: { id: 'x', amount_bucket: 'high', road_condition: 'good', ...props },
});
const box = { west: 11.4, south: 3.8, east: 11.6, north: 3.95, zoom: 13 };

afterEach(() => vi.unstubAllGlobals());

it('builds the query of the Feature 24 contract', () => {
  expect(viewportUrl(box)).toBe(
    '/v1/viewport?min_lon=11.4&min_lat=3.8&max_lon=11.6&max_lat=3.95&zoom=13',
  );
});

it('reads the GeoJSON, and shows a stale or undated report as unknown', () => {
  const fresh = new Date(now - HOUR).toISOString();
  const old = new Date(now - 200 * HOUR).toISOString();
  const got = toLocations(
    {
      features: [
        feature({ id: 'a', reported_at: fresh, waste_type: 'plastic' }),
        feature({ id: 'b', reported_at: old }),
        feature({ id: 'c' }),
        feature({ id: 'd', reported_at: fresh, amount_bucket: 'nonsense' }),
        feature({ id: 'e', reported_at: fresh }, ['x', 3]),
        null,
      ],
    },
    now,
  );
  expect(got.map((l) => [l.id, l.bucket])).toEqual([
    ['a', 'high'],
    ['b', 'unknown'],
    ['c', 'unknown'],
    ['d', 'unknown'],
  ]);
  expect(got[0]).toMatchObject({ lng: 11.5, lat: 3.86, wasteType: 'plastic', road: 'good' });
});

it('reports X-Truncated', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () =>
      Response.json(
        { type: 'FeatureCollection', features: [] },
        { headers: { 'X-Truncated': 'true' } },
      ),
    ),
  );
  await expect(fetchViewport(box)).resolves.toEqual({ locations: [], truncated: true });
});

it('turns an HTTP error or a network failure into a ViewportError', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response('{}', { status: 503 })),
  );
  await expect(fetchViewport(box)).rejects.toMatchObject({ status: 503 });
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => Promise.reject(new TypeError('offline'))),
  );
  await expect(fetchViewport(box)).rejects.toBeInstanceOf(ViewportError);
});

it('keeps fixture data inside the requested box', () => {
  const small = { west: 11.5, south: 3.85, east: 11.52, north: 3.87, zoom: 15 };
  const { features } = mockViewport(small, now);
  expect(features.length).toBeLessThan(mockViewport(box, now).features.length);
  for (const f of features) {
    const [lng = 0, lat = 0] = f.geometry.coordinates;
    expect(lng >= small.west && lng <= small.east && lat >= small.south && lat <= small.north).toBe(
      true,
    );
  }
});
