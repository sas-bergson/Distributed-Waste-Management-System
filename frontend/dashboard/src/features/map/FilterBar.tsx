import type { ReactNode } from 'react';
import { useI18n } from '../../i18n';
import { NO_FILTERS, WASTE_TYPES, type Filters, type RequestFilter } from './filters';

const Field = ({ label, children }: { label: string; children: ReactNode }) => (
  <label className="grid gap-1 text-sm font-semibold">
    {label}
    {children}
  </label>
);
export function FilterBar({ value, onChange }: { value: Filters; onChange: (f: Filters) => void }) {
  const { t, wasteType } = useI18n();
  const set = (part: Partial<Filters>) => onChange({ ...value, ...part });
  return (
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-1">
      <Field label={t.findLocation}>
        <input
          type="search"
          className="field font-normal"
          data-testid="map-search"
          placeholder={t.locationIdPlaceholder}
          value={value.search}
          onChange={(e) => set({ search: e.target.value })}
        />
      </Field>
      <Field label={t.wasteType}>
        <select
          className="field font-normal"
          data-testid="filter-waste-type"
          value={value.wasteType}
          onChange={(e) => set({ wasteType: e.target.value })}
        >
          <option value="">{t.any}</option>
          {WASTE_TYPES.map((w) => (
            <option key={w} value={w}>
              {wasteType(w)}
            </option>
          ))}
        </select>
      </Field>
      <Field label={t.spfRequest}>
        <select
          className="field font-normal"
          data-testid="filter-request"
          value={value.request}
          onChange={(e) => set({ request: e.target.value as RequestFilter })}
        >
          <option value="">{t.any}</option>
          <option value="NONE">{t.noRequest}</option>
          <option value="REQUESTED">{t.requested}</option>
          <option value="IN_PROGRESS">{t.inProgress}</option>
          <option value="COLLECTED">{t.collected}</option>
        </select>
      </Field>
      <Field label={t.lastReport}>
        <select
          className="field font-normal"
          data-testid="filter-age"
          value={value.maxAge}
          onChange={(e) => set({ maxAge: Number(e.target.value) })}
        >
          <option value={0}>{t.anyTime}</option>
          <option value={24}>{t.last24h}</option>
          <option value={72}>{t.last3d}</option>
          <option value={168}>{t.last7d}</option>
        </select>
      </Field>
      <button
        type="button"
        className="btn col-span-2 xl:col-span-1"
        data-testid="filter-reset"
        onClick={() => onChange(NO_FILTERS)}
      >
        {t.resetFilters}
      </button>
    </div>
  );
}
