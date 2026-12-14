import type { WasteLocation } from '../../api/viewport';
import { Amount, RoadLine } from '../../components/Glyph';
import { useI18n } from '../../i18n';
import type { Messages } from '../../i18n/messages';
import type { BucketId } from '../../palette';

/** Most urgent first; stale locations last. */
const URGENCY: BucketId[] = ['overflow', 'high', 'moderate', 'low', 'empty', 'unknown'];
const MAX_ROWS = 300;

export function byUrgency(a: WasteLocation, b: WasteLocation): number {
  return (
    URGENCY.indexOf(a.bucket) - URGENCY.indexOf(b.bucket) ||
    (b.reportedAt ?? 0) - (a.reportedAt ?? 0) ||
    a.id.localeCompare(b.id)
  );
}

export function age(reportedAt: number | null, t: Messages, now = Date.now()): string {
  if (reportedAt === null) return t.noReportYet;
  const hours = Math.max(0, Math.round((now - reportedAt) / 3600e3));
  return hours < 1
    ? t.underAnHour
    : hours < 48
      ? t.hoursAgo(hours)
      : t.daysAgo(Math.round(hours / 24));
}

interface Props {
  locations: WasteLocation[];
  total: number;
  selected: string | null;
  onPick: (l: WasteLocation) => void;
}

/**
 * List of the locations shown on the map, with counters (idea from the Feature 40 prototype,
 * PR #335). Picking a row selects the location and brings it into view.
 */
export function LocationList({ locations, total, selected, onPick }: Props) {
  const { t, bucketLabel, roadLabel } = useI18n();
  const sorted = [...locations].sort(byUrgency);
  const urgent = locations.filter((l) => l.bucket === 'high' || l.bucket === 'overflow').length;
  const stale = locations.filter((l) => l.bucket === 'unknown').length;
  const stat = 'rounded-md bg-panel px-3 py-1 text-sm';

  return (
    <section aria-label={t.locations} className="flex min-h-0 flex-col border-t border-line">
      <div className="flex flex-wrap items-center gap-2 px-4 py-2">
        <h2 className="mr-2 font-bold">{t.locations}</h2>
        <span className={stat} data-testid="summary-shown">
          <b>{locations.length}</b> {t.shown}
        </span>
        <span className={stat} data-testid="summary-urgent">
          <b>{urgent}</b> {t.highOrOverflow}
        </span>
        <span className={stat} data-testid="summary-stale">
          <b>{stale}</b> {t.stale}
        </span>
      </div>
      {total > 0 && locations.length === 0 ? (
        <p data-testid="map-state-no-match" className="px-4 pb-3 text-soft">
          {t.noMatch}
        </p>
      ) : (
        <ul data-testid="location-list" className="min-h-0 flex-1 overflow-y-auto px-2 pb-2">
          {sorted.slice(0, MAX_ROWS).map((l) => (
            <li key={l.id}>
              <button
                type="button"
                data-testid={`location-row-${l.id}`}
                aria-pressed={l.id === selected}
                onClick={() => onPick(l)}
                className="flex min-h-11 w-full items-center gap-3 rounded-md px-2 text-left hover:bg-panel aria-pressed:bg-panel aria-pressed:font-semibold"
              >
                <Amount id={l.bucket} />
                <span className="w-24 shrink-0">{l.id}</span>
                <span className="w-28 shrink-0">{bucketLabel(l.bucket)}</span>
                {l.road && <RoadLine id={l.road} />}
                <span className="hidden flex-1 sm:inline">{l.road && roadLabel(l.road)}</span>
                <span className="text-sm text-soft">{age(l.reportedAt, t)}</span>
              </button>
            </li>
          ))}
          {sorted.length > MAX_ROWS && (
            <li className="px-2 py-2 text-sm text-soft">{t.more(sorted.length - MAX_ROWS)}</li>
          )}
        </ul>
      )}
    </section>
  );
}
