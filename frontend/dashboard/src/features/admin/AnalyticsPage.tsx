import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { buckets } from '../../palette';
import { adminApi, ApiError, isForbidden, type VolumeSummary } from './api';
import {
  AccessDenied,
  ErrorBanner,
  Loading,
  Page,
  When,
  errorText,
  useMe,
  useMeGate,
} from './common';
import { districtChoices } from './districts';
import { useAdminText } from './messages';

/**
 * `/admin/analytics`: waste volume per amount bucket (Feature 45 contract, #149).
 * Everyone sees their own district; an admin can pick another one (`tenant_id`, T10 in #264).
 */
export function AnalyticsPage() {
  const { a } = useAdminText();
  const me = useMe();
  const gate = useMeGate(me, me.access.viewAnalytics);
  return (
    <Page title={a.analyticsTitle} intro={a.analyticsIntro}>
      {gate ?? <Analytics ownTenant={me.me!.tenant_id} canPick={me.access.pickTenant} />}
    </Page>
  );
}

function Analytics({ ownTenant, canPick }: { ownTenant: string; canPick: boolean }) {
  const { a } = useAdminText();
  /** `undefined` means the caller's own district: no `tenant_id` is sent. */
  const [picked, setPicked] = useState<string | undefined>(undefined);
  const summary = useQuery({
    queryKey: ['admin', 'volume-summary', picked ?? 'own'],
    queryFn: () => adminApi.volumeSummary(picked),
    retry: false,
    staleTime: 60_000, // #149: responses may be cached for 60 s.
  });

  return (
    <>
      {canPick && <TenantPicker own={ownTenant} value={picked} onChange={setPicked} />}
      {summary.isPending ? (
        <Loading />
      ) : summary.isError ? (
        isForbidden(summary.error) ? (
          <AccessDenied />
        ) : (
          <ErrorBanner>
            {summary.error instanceof ApiError && summary.error.status === 503
              ? a.analyticsUnavailable
              : errorText(summary.error, a)}{' '}
            <button
              type="button"
              data-testid="analytics-retry"
              className="btn ml-2"
              onClick={() => summary.refetch()}
            >
              {a.retry}
            </button>
          </ErrorBanner>
        )
      ) : (
        <Summary data={summary.data} />
      )}
    </>
  );
}

function TenantPicker({
  own,
  value,
  onChange,
}: {
  own: string;
  value: string | undefined;
  onChange: (tenant: string | undefined) => void;
}) {
  const { a } = useAdminText();
  const tenants = useQuery({
    queryKey: ['admin', 'tenants'],
    queryFn: adminApi.tenants,
    retry: false,
  });
  // The list may be refused or unavailable; the picker still offers the known districts.
  const fromApi = (tenants.data ?? []).filter((t) => t.status !== 'deleted');
  const choices = districtChoices(fromApi.map((t) => ({ id: t.id, name: t.name })));
  const ownName = choices.find((d) => d.id === own)?.name ?? own;
  return (
    <label className="flex max-w-sm flex-col gap-1">
      <span className="font-semibold">{a.district}</span>
      <select
        data-testid="analytics-tenant-picker"
        className="field"
        value={value ?? own}
        onChange={(e) => onChange(e.target.value === own ? undefined : e.target.value)}
      >
        <option value={own}>{a.myDistrict(ownName)}</option>
        {choices
          .filter((d) => d.id !== own)
          .map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
      </select>
    </label>
  );
}

function Summary({ data }: { data: VolumeSummary }) {
  const { a, lang, bucketLabel, bucketRange } = useAdminText();
  const number = new Intl.NumberFormat(lang);
  const percent = new Intl.NumberFormat(lang, { style: 'percent', maximumFractionDigits: 1 });
  const day = new Intl.DateTimeFormat(lang, { dateStyle: 'medium' });
  const date = (iso: string) => {
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? iso : day.format(d);
  };
  return (
    <div data-testid="analytics-summary" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline gap-x-6 gap-y-1 text-soft">
        <span data-testid="analytics-data-as-of" className="font-semibold text-ink">
          {a.dataAsOf} <When iso={data.data_as_of} lang={lang} />
        </span>
        <span>{a.period(date(data.from), date(data.to))}</span>
        <span>{a.lagNote}</span>
      </div>

      <div className="rounded-md border border-line bg-panel p-4">
        <p className="text-soft">{a.overflowShare}</p>
        <p data-testid="analytics-overflow-share" className="text-3xl font-extrabold">
          {percent.format(data.overflow_share)}
        </p>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-edge">
              <th className="p-2">{a.bucket}</th>
              <th className="p-2 text-right">{a.locations}</th>
              <th className="p-2 text-right">{a.reports}</th>
            </tr>
          </thead>
          <tbody>
            {buckets.map((b) => {
              const reports = data.reports.by_bucket[b.id];
              return (
                <tr key={b.id} className="border-b border-line">
                  <td className="p-2">
                    <span className="flex items-center gap-2">
                      <span
                        aria-hidden="true"
                        className="inline-block size-4 rounded-full border"
                        style={{ background: b.fill, opacity: b.opacity, borderColor: b.outline }}
                      />
                      <span className="font-semibold">{bucketLabel(b.id)}</span>
                      <span className="text-sm text-soft">{bucketRange(b.id)}</span>
                    </span>
                  </td>
                  <td
                    className="p-2 text-right tabular-nums"
                    data-testid={`analytics-locations-${b.id}`}
                  >
                    {number.format(data.locations.by_bucket[b.id] ?? 0)}
                  </td>
                  <td className="p-2 text-right tabular-nums">
                    {reports === undefined ? '—' : number.format(reports)}
                  </td>
                </tr>
              );
            })}
            <tr className="font-bold">
              <td className="p-2">{a.total}</td>
              <td className="p-2 text-right tabular-nums">{number.format(data.locations.total)}</td>
              <td className="p-2 text-right tabular-nums">{number.format(data.reports.total)}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}
