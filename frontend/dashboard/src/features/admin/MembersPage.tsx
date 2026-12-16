import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { adminApi, ApiError } from './api';
import { ErrorBanner, Loading, Page, useMeGate, When, errorText, useMe } from './common';
import { useAdminText } from './messages';
import { MEMBER_ROLES, type Membership } from './roles';

/** `/admin/members`: the members of the caller's district and their roles (RBAC, #174). */
export function MembersPage() {
  const { a, lang } = useAdminText();
  const me = useMe();
  const gate = useMeGate(me, me.access.viewMembers);
  const tenantId = me.me?.tenant_id ?? '';
  return (
    <Page title={a.membersTitle} intro={me.me ? a.membersIntro(tenantId) : undefined}>
      {gate ?? (
        <MembersTable
          tenantId={tenantId}
          myId={me.me!.user_id}
          canEdit={me.access.editMembers}
          lang={lang}
        />
      )}
    </Page>
  );
}

function MembersTable({
  tenantId,
  myId,
  canEdit,
  lang,
}: {
  tenantId: string;
  myId: string;
  canEdit: boolean;
  lang: string;
}) {
  const { a } = useAdminText();
  const client = useQueryClient();
  const key = ['admin', 'members', tenantId];
  const list = useQuery({ queryKey: key, queryFn: () => adminApi.members(tenantId), retry: false });
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState('');

  const change = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: string }) =>
      adminApi.setRole(tenantId, userId, role),
    onMutate: () => {
      setError(null);
      setSaved('');
    },
    onSuccess: (updated, { userId, role }) => {
      client.setQueryData<Membership[]>(key, (old) =>
        old?.map((m) => (m.user_id === userId ? { ...m, ...updated, role } : m)),
      );
      setSaved(a.roleSaved(userId, a.roles[role] ?? role));
    },
    onError: (e) => {
      setError(errorText(e, a));
      // The list may be out of date (someone else changed it): read it again.
      if (e instanceof ApiError && (e.status === 404 || e.status === 409)) {
        void client.invalidateQueries({ queryKey: key });
      }
    },
  });

  if (list.isPending) return <Loading />;
  if (list.isError) {
    return (
      <ErrorBanner>
        {errorText(list.error, a)}{' '}
        <button type="button" className="link" onClick={() => list.refetch()}>
          {a.retry}
        </button>
      </ErrorBanner>
    );
  }

  return (
    <>
      {error && <ErrorBanner onClose={() => setError(null)}>{error}</ErrorBanner>}
      {!canEdit && <p className="text-soft">{a.readOnly}</p>}
      <p role="status" aria-live="polite" className="sr-only">
        {saved}
      </p>
      <div className="overflow-x-auto">
        <table data-testid="admin-members-table" className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-edge">
              <th className="p-2">{a.user}</th>
              <th className="p-2">{a.role}</th>
              <th className="p-2">{a.memberSince}</th>
              {canEdit && <th className="p-2">{a.actions}</th>}
            </tr>
          </thead>
          <tbody>
            {list.data.length === 0 && (
              <tr>
                <td colSpan={4} className="p-2 text-soft">
                  {a.noMembers}
                </td>
              </tr>
            )}
            {list.data.map((m) => {
              const choices = MEMBER_ROLES.includes(m.role as (typeof MEMBER_ROLES)[number])
                ? MEMBER_ROLES
                : [m.role, ...MEMBER_ROLES];
              return (
                <tr
                  key={m.user_id}
                  data-testid={`admin-member-row-${m.user_id}`}
                  className="border-b border-line"
                >
                  <td className="p-2 font-mono text-sm">
                    {m.user_id}
                    {m.user_id === myId && <span className="ml-2 text-soft">({a.you})</span>}
                  </td>
                  <td className="p-2" data-testid={`admin-member-role-${m.user_id}`}>
                    {a.roles[m.role] ?? m.role} <code className="text-sm text-soft">{m.role}</code>
                  </td>
                  <td className="p-2">
                    <When iso={m.created_at} lang={lang} />
                  </td>
                  {canEdit && (
                    <td className="p-2">
                      <select
                        data-testid={`admin-member-role-select-${m.user_id}`}
                        aria-label={a.roleOf(m.user_id)}
                        className="field"
                        value={m.role}
                        disabled={change.isPending}
                        onChange={(e) => change.mutate({ userId: m.user_id, role: e.target.value })}
                      >
                        {choices.map((r) => (
                          <option key={r} value={r}>
                            {a.roles[r] ?? r}
                          </option>
                        ))}
                      </select>
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
