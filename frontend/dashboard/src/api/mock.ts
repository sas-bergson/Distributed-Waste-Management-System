import type { Bounds } from './viewport';

/**
 * Fixture data in the shape of GET /v1/viewport, for `pnpm dev:mock` and E2E tests.
 * Fictional locations in Yaoundé, covering every amount, road condition and a stale report.
 */
const AMOUNTS = ['empty', 'low', 'moderate', 'high', 'overflow'];
const ROADS = ['good', 'degraded', 'unpaved', 'impassable'];
const TYPES = ['household', 'plastic', 'organic', 'construction', 'mixed'];

function random(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function mockFeatures(now = Date.now(), count = 80) {
  const r = random(40);
  return Array.from({ length: count }, (_, i) => {
    const hours = i % 11 === 0 ? 200 : r() * 96;
    return {
      type: 'Feature' as const,
      geometry: { type: 'Point' as const, coordinates: [11.46 + r() * 0.1, 3.82 + r() * 0.1] },
      properties: {
        id: `loc-${String(i + 1).padStart(3, '0')}`,
        amount_bucket: AMOUNTS[i % AMOUNTS.length],
        waste_type: TYPES[Math.floor(r() * TYPES.length)],
        road_condition: ROADS[Math.floor(r() * ROADS.length)],
        reported_at: new Date(now - hours * 3600e3).toISOString(),
      },
    };
  });
}

export function mockViewport(b: Bounds, now = Date.now()) {
  const features = mockFeatures(now).filter(({ geometry: { coordinates: c } }) => {
    const [lng = 0, lat = 0] = c;
    return lng >= b.west && lng <= b.east && lat >= b.south && lat <= b.north;
  });
  return { type: 'FeatureCollection', features };
}
