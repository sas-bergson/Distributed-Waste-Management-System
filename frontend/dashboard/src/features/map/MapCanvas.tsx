import type { FeatureCollection, Polygon } from 'geojson';
import maplibregl, { type LayerSpecification, type StyleSpecification } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { useEffect, useRef } from 'react';
import type { Bounds, WasteLocation } from '../../api/viewport';
import { config } from '../../lib/env';
import { baseMap } from '../../palette';
import { amountSvg, roadSvg } from '../../palette/svg';
import districts from './districts.json';

const outlines = districts as unknown as FeatureCollection<Polygon>;

export type Basemap = 'street' | 'outlines';

/**
 * Street map: OpenFreeMap vector tiles (OpenStreetMap data). Unlike tile.openstreetmap.org, it
 * needs no key and no Referer, so it also works when the page is opened from a file.
 * VITE_MAP_STYLE_URL replaces it, for a deployment with its own tile service.
 */
export const STREET_STYLE = config.mapStyleUrl ?? 'https://tiles.openfreemap.org/styles/positron';

const districtSource = {
  type: 'geojson' as const,
  data: outlines,
  attribution: 'geoBoundaries',
};
const border: LayerSpecification = {
  id: 'dwms-border',
  type: 'line',
  source: 'dwms-districts',
  paint: { 'line-color': '#8f8a80', 'line-width': 1.2 },
};

/** District outlines only: no network needed. */
const outlineStyle: StyleSpecification = {
  version: 8,
  sources: { 'dwms-districts': districtSource },
  layers: [
    { id: 'sea', type: 'background', paint: { 'background-color': '#ffffff' } },
    { id: 'land', type: 'fill', source: 'dwms-districts', paint: { 'fill-color': baseMap } },
    border,
  ],
};

/** Draws the district borders over the street map. */
const withBorders = (_: StyleSpecification | undefined, next: StyleSpecification) => ({
  ...next,
  sources: { ...next.sources, 'dwms-districts': districtSource },
  layers: [...next.layers, border],
});

const HOME: [[number, number], [number, number]] = [
  [11.44, 3.8],
  [11.568, 3.935],
];
const DEBOUNCE_MS = 200;

export interface Marked extends WasteLocation {
  /** Text read by screen readers. */
  name: string;
  requested: boolean;
}

interface Props {
  locations: Marked[];
  selected: string | null;
  dimmed: boolean;
  basemap: Basemap;
  /** Location to bring into view; a new object moves the map again. */
  focus: { lng: number; lat: number } | null;
  onSelect: (id: string) => void;
  onMove: (b: Bounds) => void;
  onFail: () => void;
  /** The street map could not load (offline): the map falls back to the outlines. */
  onStreetFail: () => void;
  label: string;
}

export default function MapCanvas(p: Props) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const markers = useRef(new Map<string, { marker: maplibregl.Marker; key: string }>());
  const on = useRef(p);
  const shown = useRef<Basemap>('outlines');
  const waitingForStreet = useRef(false);
  const showRef = useRef<((b: Basemap) => void) | null>(null);
  useEffect(() => {
    on.current = p;
  });

  useEffect(() => {
    const held = markers.current;
    let m: maplibregl.Map;
    try {
      m = new maplibregl.Map({
        container: box.current!,
        style: outlineStyle,
        bounds: HOME,
        fitBoundsOptions: { padding: 12 },
        minZoom: 9,
        maxZoom: 18,
        attributionControl: { compact: true },
      });
    } catch {
      on.current.onFail(); // No WebGL in this browser.
      return;
    }
    map.current = m;
    m.dragRotate.disable();
    m.touchZoomRotate.disableRotation();
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
    const show = (b: Basemap) => {
      shown.current = b;
      waitingForStreet.current = b === 'street';
      if (b === 'street') m.setStyle(STREET_STYLE, { transformStyle: withBorders });
      else m.setStyle(outlineStyle);
    };
    showRef.current = show;
    // The outline style can finish loading after the street map was asked for: only the
    // street style, which has sources of its own, ends the wait.
    m.on('style.load', () => {
      const sources = Object.keys(m.getStyle().sources ?? {});
      if (sources.some((id) => id !== 'dwms-districts')) waitingForStreet.current = false;
    });
    m.on('error', (e) => {
      if (waitingForStreet.current) {
        waitingForStreet.current = false;
        show('outlines');
        on.current.onStreetFail();
      } else if (!(e as { sourceId?: string }).sourceId) console.error(e.error);
      // A missing tile (offline, slow network) is not worth a message.
    });
    if (on.current.basemap === 'street') show('street');
    {
      for (const f of outlines.features) {
        const ring = f.geometry.coordinates[0]!;
        const el = document.createElement('span');
        el.className = 'district';
        el.textContent = String(f.properties?.name).replace('Yaoundé ', 'Ydé ');
        const mean = (i: 0 | 1) => ring.reduce((s, c) => s + c[i]!, 0) / ring.length;
        new maplibregl.Marker({ element: el }).setLngLat([mean(0), mean(1)]).addTo(m);
      }
    }
    let timer: ReturnType<typeof setTimeout>;
    const tell = () => {
      const b = m.getBounds();
      const r = (n: number) => +n.toFixed(4);
      on.current.onMove({
        west: r(b.getWest()),
        south: r(b.getSouth()),
        east: r(b.getEast()),
        north: r(b.getNorth()),
        zoom: Math.round(m.getZoom()),
      });
    };
    tell();
    m.on('moveend', () => {
      clearTimeout(timer);
      timer = setTimeout(tell, DEBOUNCE_MS);
    });
    return () => {
      clearTimeout(timer);
      held.clear();
      m.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    const m = map.current;
    if (!m) return;
    const keep = new Set(p.locations.map((l) => l.id));
    for (const [id, { marker }] of markers.current)
      if (!keep.has(id)) {
        marker.remove();
        markers.current.delete(id);
      }
    for (const l of p.locations) {
      let held = markers.current.get(l.id);
      if (!held) {
        const el = document.createElement('button');
        el.type = 'button';
        el.className = 'marker';
        el.dataset.testid = `map-marker-${l.id}`;
        el.addEventListener('click', (e) => {
          e.stopPropagation();
          on.current.onSelect(l.id);
        });
        const marker = new maplibregl.Marker({ element: el }).setLngLat([l.lng, l.lat]).addTo(m);
        held = { marker, key: '' };
        markers.current.set(l.id, held);
      }
      const el = held.marker.getElement();
      const key = [l.bucket, l.road, l.requested].join();
      if (held.key !== key) {
        held.key = key;
        // The SVG is built from palette.json only, never from text sent by a service.
        el.innerHTML = `${amountSvg(l.bucket)}${l.road ? roadSvg(l.road, 22) : ''}${l.requested ? '<i class="requested"></i>' : ''}`;
        el.dataset.amountBucket = l.bucket;
        el.style.zIndex = l.bucket === 'overflow' ? '3' : l.bucket === 'high' ? '2' : '1';
      }
      el.setAttribute('aria-label', l.name);
      el.setAttribute('aria-pressed', String(l.id === p.selected));
    }
  }, [p.locations, p.selected]);

  useEffect(() => {
    if (shown.current !== p.basemap) showRef.current?.(p.basemap);
  }, [p.basemap]);

  useEffect(() => {
    const m = map.current;
    if (p.focus && m)
      m.easeTo({
        center: [p.focus.lng, p.focus.lat],
        zoom: Math.max(m.getZoom(), 14),
        duration: 400,
      });
  }, [p.focus]);

  // The inner element belongs to MapLibre, whose stylesheet sets its position.
  return (
    <div
      role="region"
      aria-label={p.label}
      data-testid="map-view"
      className={`absolute inset-0 transition-opacity basemap-${p.basemap} ${p.dimmed ? 'opacity-50' : ''}`}
    >
      <div ref={box} className="size-full" />
    </div>
  );
}
