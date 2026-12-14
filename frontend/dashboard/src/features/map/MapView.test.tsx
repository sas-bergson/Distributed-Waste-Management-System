import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useEffect } from 'react';
import { afterEach, expect, it, vi } from 'vitest';
import type { Marked } from './MapCanvas';
import { MapView } from './MapView';

// MapLibre needs WebGL, which jsdom lacks: a stand-in renders one button per marker.
vi.mock('./MapCanvas', () => ({
  default: function MapStandIn(p: {
    locations: Marked[];
    onSelect: (id: string) => void;
    onMove: (b: object) => void;
  }) {
    const { onMove } = p;
    useEffect(
      () => onMove({ west: 11.4, south: 3.8, east: 11.6, north: 3.95, zoom: 13 }),
      [onMove],
    );
    return p.locations.map((l) => (
      <button key={l.id} data-testid={`map-marker-${l.id}`} onClick={() => p.onSelect(l.id)}>
        {l.name}
      </button>
    ));
  },
}));

const recent = new Date(Date.now() - 3600e3).toISOString();
const feature = (id: string, amount_bucket: string) => ({
  type: 'Feature',
  geometry: { type: 'Point', coordinates: [11.5, 3.86] },
  properties: {
    id,
    amount_bucket,
    waste_type: 'mixed',
    road_condition: 'degraded',
    reported_at: recent,
  },
});
const answer = (features: object[], headers: Record<string, string> = {}) =>
  Response.json({ type: 'FeatureCollection', features }, { headers });

function show(fetch: (...a: unknown[]) => Promise<Response>) {
  vi.stubGlobal('fetch', vi.fn(fetch));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MapView />
    </QueryClientProvider>,
  );
}
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it('shows the locations of the viewport, filters them, and opens the details of one', async () => {
  show(async () => answer([feature('loc-1', 'overflow'), feature('loc-2', 'low')]));
  expect((await screen.findByTestId('map-count')).textContent).toContain('2 of 2 locations shown');
  expect(screen.getByTestId('map-marker-loc-1').textContent).toContain(
    'Overflow waste, Degraded road, location loc-1',
  );

  await userEvent.click(screen.getByTestId('filter-bucket-low'));
  expect(screen.getByTestId('map-count').textContent).toContain('1 of 2 locations shown');
  expect(screen.queryByTestId('map-marker-loc-2')).toBeNull();
  await userEvent.click(screen.getByTestId('filter-reset'));
  expect(screen.getByTestId('map-count').textContent).toContain('2 of 2 locations shown');

  await userEvent.click(screen.getByTestId('map-marker-loc-1'));
  expect(screen.getByTestId('location-detail-drawer').textContent).toContain('Overflow');
});

it('selects a location from the list under the map', async () => {
  show(async () => answer([feature('loc-1', 'low'), feature('loc-2', 'overflow')]));
  const rows = await screen.findAllByTestId(/^location-row-/);
  expect(rows.map((r) => r.dataset.testid)).toEqual(['location-row-loc-2', 'location-row-loc-1']);
  await userEvent.click(rows[1]!);
  expect(screen.getByTestId('location-detail-drawer').textContent).toContain('Location loc-1');
  await userEvent.click(screen.getByTestId('filter-bucket-low'));
  await userEvent.click(screen.getByTestId('filter-bucket-overflow'));
  expect(screen.getByTestId('map-state-no-match')).toBeTruthy();
});

it('says when the area is empty and when the answer was truncated', async () => {
  show(async () => answer([], { 'X-Truncated': 'true' }));
  expect(await screen.findByTestId('map-state-empty')).toBeTruthy();
  expect(screen.getByTestId('map-truncated')).toBeTruthy();
});

it('offers a retry when the map service keeps failing', { timeout: 10_000 }, async () => {
  // The first call and its two automatic retries fail; the operator's retry succeeds.
  let calls = 0;
  show(async () =>
    ++calls <= 3 ? new Response('{}', { status: 503 }) : answer([feature('a', 'high')]),
  );
  await userEvent.click(await screen.findByRole('button', { name: 'Retry' }, { timeout: 6000 }));
  await waitFor(() => expect(screen.getByTestId('map-count').textContent).toContain('1 of 1'));
  expect(screen.queryByTestId('map-state-error')).toBeNull();
});
