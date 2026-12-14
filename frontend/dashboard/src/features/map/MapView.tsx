import { useMemo, useState } from 'react';
import { ViewportError, type Bounds } from '../../api/viewport';
import { Amount, RoadLine } from '../../components/Glyph';
import { useI18n } from '../../i18n';
import { config } from '../../lib/env';
import { FilterBar } from './FilterBar';
import { applyFilters, NO_FILTERS, stageOf, type RequestStatus } from './filters';
import { Legend } from './Legend';
import { LocationList } from './LocationList';
import MapCanvas, { type Basemap, type Marked } from './MapCanvas';
import { useViewport } from './useViewport';

const NO_REQUESTS: ReadonlyMap<string, RequestStatus> = new Map();

interface Props {
  /** Request state of each location, provided by the SPF queue (Feature 41). */
  requests?: ReadonlyMap<string, RequestStatus>;
}

/** Feature 40: viewport-scoped map of waste locations, with legend and filters. */
export function MapView({ requests = NO_REQUESTS }: Props) {
  const { t, lang, bucketLabel, roadLabel, wasteType } = useI18n();
  const [bounds, setBounds] = useState<Bounds | null>(null);
  const [filters, setFilters] = useState(NO_FILTERS);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [noWebGl, setNoWebGl] = useState(false);
  const [basemap, setBasemap] = useState<Basemap>(config.streetMap ? 'street' : 'outlines');
  const [streetFailed, setStreetFailed] = useState(false);
  const [focus, setFocus] = useState<{ lng: number; lat: number } | null>(null);
  const q = useViewport(bounds);

  const all = q.data?.locations;
  const shown = useMemo<Marked[]>(
    () =>
      applyFilters(all ?? [], filters, requests).map((l) => ({
        ...l,
        name: t.describe(bucketLabel(l.bucket), roadLabel(l.road), l.id),
        requested: ['REQUESTED', 'IN_PROGRESS'].includes(stageOf(requests.get(l.id))),
      })),
    [all, filters, requests, t, bucketLabel, roadLabel],
  );
  const selected = all?.find((l) => l.id === selectedId) ?? null;
  const empty = q.isSuccess && !q.isPlaceholderData && all?.length === 0;
  const notice = 'rounded-md border bg-white px-3 py-2 text-[15px] shadow';

  return (
    <div className="grid min-h-0 flex-1 xl:grid-cols-[300px_1fr]">
      <aside className="grid content-start gap-4 overflow-y-auto border-b border-line p-4 xl:border-r xl:border-b-0">
        <FilterBar value={filters} onChange={setFilters} />
        <Legend value={filters} onChange={setFilters} />
      </aside>

      <div className="grid min-h-0 grid-rows-[minmax(360px,1fr)_minmax(0,220px)]">
        <section className="relative">
          {noWebGl ? (
            <p role="alert" className="p-6">
              {t.noWebGl}
            </p>
          ) : (
            <MapCanvas
              locations={shown}
              selected={selectedId}
              dimmed={q.isError}
              basemap={basemap}
              focus={focus}
              onSelect={setSelectedId}
              onMove={setBounds}
              onFail={() => setNoWebGl(true)}
              onStreetFail={() => {
                setBasemap('outlines');
                setStreetFailed(true);
              }}
              label={t.mapLabel}
            />
          )}

          <div className="pointer-events-none absolute inset-x-3 top-3 z-10 grid justify-items-start gap-2">
            {all && (
              <p data-testid="map-count" className={`${notice} border-line`} aria-live="polite">
                {t.count(shown.length, all.length)}
              </p>
            )}
            {q.isFetching && (
              <p data-testid="map-state-loading" role="status" className={`${notice} border-line`}>
                {t.loading}
              </p>
            )}
            {q.data?.truncated && (
              <p data-testid="map-truncated" className={`${notice} border-late bg-late-bg`}>
                {t.truncated}
              </p>
            )}
            {empty && (
              <p data-testid="map-state-empty" className={`${notice} border-line`}>
                {t.empty}
              </p>
            )}
            {q.isError && !q.isFetching && (
              <div
                data-testid="map-state-error"
                role="alert"
                className={`${notice} pointer-events-auto flex items-center gap-3 border-late bg-late-bg`}
              >
                {q.error instanceof ViewportError && q.error.status === 401
                  ? t.sessionEnded
                  : t.loadFailed}
                <button type="button" className="btn" onClick={() => void q.refetch()}>
                  {t.retry}
                </button>
              </div>
            )}
            {streetFailed && basemap === 'outlines' && (
              <p data-testid="map-street-unavailable" className={`${notice} border-line`}>
                {t.streetUnavailable}
              </p>
            )}
          </div>

          {selected && (
            <aside
              data-testid="location-detail-drawer"
              aria-label={t.location(selected.id)}
              className="absolute top-3 right-3 z-20 w-[min(340px,calc(100%-24px))] rounded-md border border-line bg-white p-4 shadow-lg"
            >
              <div className="flex items-start justify-between gap-2">
                <h2 className="text-lg font-bold">{t.location(selected.id)}</h2>
                <button
                  type="button"
                  className="btn"
                  aria-label={t.closeDetails}
                  onClick={() => setSelectedId(null)}
                >
                  ×
                </button>
              </div>
              <dl className="mt-2 grid grid-cols-[auto_1fr] items-center gap-x-3 gap-y-2 text-[15px]">
                <dt className="font-semibold">{t.amount}</dt>
                <dd className="flex items-center gap-2">
                  <Amount id={selected.bucket} />
                  {bucketLabel(selected.bucket)}
                </dd>
                <dt className="font-semibold">{t.road}</dt>
                <dd className="flex items-center gap-2">
                  {selected.road && <RoadLine id={selected.road} />}
                  {roadLabel(selected.road)}
                </dd>
                <dt className="font-semibold">{t.wasteType}</dt>
                <dd>{wasteType(selected.wasteType)}</dd>
                <dt className="font-semibold">{t.lastReport}</dt>
                <dd>
                  {selected.reportedAt
                    ? new Date(selected.reportedAt).toLocaleString(
                        lang === 'fr' ? 'fr-FR' : 'en-GB',
                      )
                    : t.none}
                </dd>
              </dl>
            </aside>
          )}

          {!noWebGl && (
            <button
              type="button"
              data-testid="map-basemap-toggle"
              className="btn absolute bottom-8 left-3 z-10 shadow"
              onClick={() => {
                setStreetFailed(false);
                setBasemap((b) => (b === 'street' ? 'outlines' : 'street'));
              }}
            >
              {basemap === 'street' ? t.districtsOnly : t.streetMap}
            </button>
          )}
        </section>

        <LocationList
          locations={shown}
          total={all?.length ?? 0}
          selected={selectedId}
          onPick={(l) => {
            setSelectedId(l.id);
            setFocus({ lng: l.lng, lat: l.lat });
          }}
        />
      </div>
    </div>
  );
}
