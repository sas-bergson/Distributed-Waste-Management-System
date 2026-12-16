import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, type FormEvent, type ReactNode } from 'react';
import { adminApi, ApiError, isUnauthenticated } from './api';
import { useAdminText, type AdminMessages } from './messages';
import { accessFor, primaryMembership, type Access, type Membership } from './roles';

/** The caller's membership and rights, from `GET /v1/api/me/memberships`. */
export function useMe(): {
  me: Membership | null;
  access: Access;
  isPending: boolean;
  error: unknown;
  refetch: () => unknown;
} {
  const q = useQuery({ queryKey: ['admin', 'me'], queryFn: adminApi.myMemberships, retry: false });
  const me = q.data ? primaryMembership(q.data) : null;
  return {
    me,
    access: accessFor(me?.role),
    isPending: q.isPending,
    error: q.error,
    refetch: q.refetch,
  };
}

/** A message the user can act on, from the error code of the contracts. */
export function errorText(e: unknown, a: AdminMessages): string {
  if (!(e instanceof ApiError)) return a.errors.generic;
  if (e.status === 0) return a.errors.network;
  if (e.status === 401) return a.sessionEnded;
  switch (e.code) {
    case 'last_admin':
      return a.errors.last_admin;
    case 'tenant_conflict':
      return a.errors.tenant_conflict;
    case 'rate_limited':
      return a.errors.rate_limited;
  }
  if (e.status === 403) return a.errors.forbidden;
  if (e.status === 404) return a.errors.not_found;
  if (e.status === 409) return a.errors.tenant_conflict;
  if (e.status === 422 || e.status === 400) return a.errors.invalid;
  if (e.status === 429) return a.errors.rate_limited;
  return a.errors.generic;
}

export function Page({
  title,
  intro,
  children,
}: {
  title: string;
  intro?: string;
  children: ReactNode;
}) {
  return (
    <section className="mx-auto w-full max-w-5xl overflow-y-auto p-4 sm:p-6">
      <h2 className="text-xl font-extrabold">{title}</h2>
      {intro && <p className="mt-1 text-soft">{intro}</p>}
      <div className="mt-4 flex flex-col gap-4">{children}</div>
    </section>
  );
}

export function AccessDenied() {
  const { a } = useAdminText();
  return (
    <div
      data-testid="admin-access-denied"
      role="alert"
      className="rounded-md border border-late bg-late-bg p-4 text-ink"
    >
      <p className="font-bold">{a.accessDenied}</p>
      <p className="mt-1">{a.accessDeniedBody}</p>
    </div>
  );
}

export function ErrorBanner({ children, onClose }: { children: ReactNode; onClose?: () => void }) {
  const { a } = useAdminText();
  return (
    <div
      data-testid="admin-error"
      role="alert"
      className="flex items-start gap-3 rounded-md border border-late bg-late-bg p-3"
    >
      <p className="flex-1">{children}</p>
      {onClose && (
        <button type="button" className="btn" onClick={onClose}>
          {a.close}
        </button>
      )}
    </div>
  );
}

export function Loading() {
  const { a } = useAdminText();
  return (
    <p role="status" className="text-soft">
      {a.loading}
    </p>
  );
}

/**
 * Hook: what to show while the membership loads or when it fails. Returns `null` when the page can
 * go on and render its content.
 */
export function useMeGate(me: ReturnType<typeof useMe>, allowed: boolean) {
  const { a } = useAdminText();
  if (me.isPending) return <Loading />;
  if (me.error) {
    return (
      <ErrorBanner>
        {isUnauthenticated(me.error) ? a.sessionEnded : a.loadFailed}{' '}
        <button type="button" className="link" onClick={() => me.refetch()}>
          {a.retry}
        </button>
      </ErrorBanner>
    );
  }
  if (!me.me) return <ErrorBanner>{a.noMembership}</ErrorBanner>;
  if (!allowed) return <AccessDenied />;
  return null;
}

/** A modal form with one confirm button (`admin-confirm`). Escape or Cancel closes it. */
export function Dialog({
  title,
  children,
  confirmLabel,
  busy,
  danger,
  onConfirm,
  onCancel,
}: {
  title: string;
  children?: ReactNode;
  confirmLabel: string;
  busy?: boolean;
  danger?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const { a } = useAdminText();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const first = box.current?.querySelector<HTMLElement>('input, textarea, button');
    first?.focus();
  }, []);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!busy) onConfirm();
  };
  return (
    <div className="fixed inset-0 z-20 grid place-items-center bg-ink/40 p-4">
      <div
        ref={box}
        role="dialog"
        aria-modal="true"
        aria-labelledby="admin-dialog-title"
        className="w-full max-w-md rounded-lg bg-white p-5 shadow-xl"
        onKeyDown={(e) => e.key === 'Escape' && onCancel()}
      >
        <form onSubmit={submit} className="flex flex-col gap-3">
          <h3 id="admin-dialog-title" className="text-lg font-bold">
            {title}
          </h3>
          {children}
          <div className="mt-2 flex justify-end gap-2">
            <button type="button" className="btn" onClick={onCancel}>
              {a.cancel}
            </button>
            <button
              type="submit"
              data-testid="admin-confirm"
              className={danger ? 'btn border-late bg-late text-white' : 'btn btn-main'}
              disabled={busy}
            >
              {confirmLabel}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

/** Formats a date-time in the interface language; the raw value is kept for screen readers. */
export function When({ iso, lang }: { iso: string; lang: string }) {
  const d = new Date(iso);
  const text = Number.isNaN(d.getTime())
    ? iso
    : new Intl.DateTimeFormat(lang, { dateStyle: 'medium', timeStyle: 'short' }).format(d);
  return <time dateTime={iso}>{text}</time>;
}
