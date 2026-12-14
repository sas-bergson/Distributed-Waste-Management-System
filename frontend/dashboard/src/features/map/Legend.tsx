import { Amount, RoadLine } from '../../components/Glyph';
import { useI18n } from '../../i18n';
import { buckets, roads } from '../../palette';
import { toggle, type Filters } from './filters';

/** Legend and filter in one: both dimensions stay visible, and unticking an entry hides it. */
export function Legend({ value, onChange }: { value: Filters; onChange: (f: Filters) => void }) {
  const { t, bucketLabel, bucketRange, roadLabel } = useI18n();
  const row =
    'flex min-h-9 items-center gap-2 pr-2 text-[15px] has-[input:not(:checked)]:text-soft has-[input:not(:checked)]:line-through';
  return (
    <div data-testid="map-legend" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-1">
      <fieldset>
        <legend className="pb-1 font-bold">{t.wasteAmount}</legend>
        {buckets.map((b) => (
          <label key={b.id} className={row}>
            <input
              type="checkbox"
              className="size-4 accent-act"
              data-testid={`filter-bucket-${b.id}`}
              checked={!value.hiddenBuckets.includes(b.id)}
              onChange={() =>
                onChange({ ...value, hiddenBuckets: toggle(value.hiddenBuckets, b.id) })
              }
            />
            <Amount id={b.id} scale={1.2} />
            {bucketLabel(b.id)}
            <span className="text-sm text-soft">{bucketRange(b.id)}</span>
          </label>
        ))}
      </fieldset>
      <fieldset>
        <legend className="pb-1 font-bold">{t.roadCondition}</legend>
        {roads.map((r) => (
          <label key={r.id} className={row}>
            <input
              type="checkbox"
              className="size-4 accent-act"
              data-testid={`filter-road-${r.id}`}
              checked={!value.hiddenRoads.includes(r.id)}
              onChange={() => onChange({ ...value, hiddenRoads: toggle(value.hiddenRoads, r.id) })}
            />
            <RoadLine id={r.id} />
            {roadLabel(r.id)}
          </label>
        ))}
        <p className="flex min-h-9 items-center gap-2 text-[15px]">
          <i className="ml-6 size-3 rounded-full bg-petrol" />
          {t.spfRequested}
        </p>
      </fieldset>
    </div>
  );
}
