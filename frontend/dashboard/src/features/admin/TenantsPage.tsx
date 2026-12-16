import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { adminApi, ApiError, type Tenant } from './api';
import { Dialog, ErrorBanner, Loading, Page, errorText, useMe, useMeGate } from './common';
import { useAdminText } from './messages';

type Pending = { kind: 'rename' | 'suspend' | 'delete'; tenant: Tenant } | null;

/**
 * `/admin/tenants`: districts and their lifecycle (Tenant CRUD, #311).
 * A district admin sees and renames their own district. A platform admin sees every district
 * and can suspend, reactivate and (soft) delete them, each through its own endpoint.
 */
export function TenantsPage() {
  const { a } = useAdminText();
  const me = useMe();
  const gate = useMeGate(me, me.access.viewTenants);
  return (
    <Page
      title={a.tenantsTitle}
      intro={me.me ? (me.access.manageTenants ? a.tenantsIntro : a.tenantsIntroOwn) : undefined}
    >
      {gate ?? <TenantsTable ownTenant={me.me!.tenant_id} platform={me.access.manageTenants} />}
    </Page>
  );
}

function TenantsTable({ ownTenant, platform }: { ownTenant: string; platform: boolean }) {
  const { a } = useAdminText();
  const client = useQueryClient();
  const key = ['admin', 'tenants'];
  const list = useQuery({ queryKey: key, queryFn: adminApi.tenants, retry: false });
  const [pending, setPending] = useState<Pending>(null);
  const [text, setText] = useState('');
  const [error, setError] = useState<string | null>(null);

  const replace = (t: Tenant) =>
    client.setQueryData<Tenant[]>(key, (old) => old?.map((x) => (x.id === t.id ? t : x)));

  const action = useMutation({
    mutationFn: async ({ kind, tenant }: { kind: string; tenant: Tenant }): Promise<Tenant> => {
      switch (kind) {
        case 'rename':
          return adminApi.renameTenant(tenant.id, text.trim());
        case 'suspend':
          return adminApi.suspendTenant(tenant.id, text);
        case 'reactivate':
          return adminApi.reactivateTenant(tenant.id);
        default:
          await adminApi.deleteTenant(tenant.id);
          return { ...tenant, status: 'deleted' };
      }
    },
    onMutate: () => setError(null),
    onSuccess: (t) => {
      replace(t);
      setPending(null);
    },
    onError: (e) => {
      setError(errorText(e, a));
      setPending(null);
      // 409: someone else changed the district first; 404: it is gone. Show the real state.
      if (e instanceof ApiError && (e.status === 409 || e.status === 404)) {
        void client.invalidateQueries({ queryKey: key });
      }
    },
  });

  const open = (kind: 'rename' | 'suspend' | 'delete', tenant: Tenant) => {
    setText(kind === 'rename' ? tenant.name : '');
    setPending({ kind, tenant });
  };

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
      <div className="overflow-x-auto">
        <table data-testid="admin-tenants-table" className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-edge">
              <th className="p-2">{a.name}</th>
              <th className="p-2">{a.slug}</th>
              <th className="p-2">{a.status}</th>
              <th className="p-2">{a.actions}</th>
            </tr>
          </thead>
          <tbody>
            {list.data.length === 0 && (
              <tr>
                <td colSpan={4} className="p-2 text-soft">
                  {a.noTenants}
                </td>
              </tr>
            )}
            {list.data.map((t) => {
              const live = t.status !== 'deleted';
              const canRename = live && (platform || t.id === ownTenant);
              const busy = action.isPending;
              return (
                <tr
                  key={t.id}
                  data-testid={`admin-tenant-row-${t.id}`}
                  className="border-b border-line"
                >
                  <td className="p-2 font-semibold">{t.name}</td>
                  <td className="p-2 font-mono text-sm">{t.slug}</td>
                  <td className="p-2">
                    <span data-testid={`admin-tenant-status-${t.id}`} data-status={t.status}>
                      {a.statuses[t.status] ?? t.status}
                    </span>
                    {t.status === 'suspended' && t.suspended_reason && (
                      <span className="block text-sm text-soft">
                        {a.reasonShown(t.suspended_reason)}
                      </span>
                    )}
                  </td>
                  <td className="p-2">
                    <div className="flex flex-wrap gap-2">
                      {canRename && (
                        <button
                          type="button"
                          className="btn"
                          data-testid={`admin-tenant-edit-${t.id}`}
                          disabled={busy}
                          onClick={() => open('rename', t)}
                        >
                          {a.rename}
                        </button>
                      )}
                      {platform && t.status === 'active' && (
                        <button
                          type="button"
                          className="btn"
                          data-testid={`admin-tenant-suspend-${t.id}`}
                          disabled={busy}
                          onClick={() => open('suspend', t)}
                        >
                          {a.suspend}
                        </button>
                      )}
                      {platform && t.status === 'suspended' && (
                        <>
                          <button
                            type="button"
                            className="btn"
                            data-testid={`admin-tenant-reactivate-${t.id}`}
                            disabled={busy}
                            onClick={() => action.mutate({ kind: 'reactivate', tenant: t })}
                          >
                            {a.reactivate}
                          </button>
                          <button
                            type="button"
                            className="btn border-late text-late"
                            data-testid={`admin-tenant-delete-${t.id}`}
                            disabled={busy}
                            onClick={() => open('delete', t)}
                          >
                            {a.remove}
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {pending?.kind === 'rename' && (
        <Dialog
          title={a.renameTitle(pending.tenant.name)}
          confirmLabel={a.save}
          busy={action.isPending || !text.trim() || text.trim() === pending.tenant.name}
          onConfirm={() => action.mutate(pending)}
          onCancel={() => setPending(null)}
        >
          <label className="flex flex-col gap-1">
            <span className="font-semibold">{a.newName}</span>
            <input
              data-testid="admin-tenant-name-input"
              className="field"
              value={text}
              maxLength={120}
              required
              onChange={(e) => setText(e.target.value)}
            />
          </label>
        </Dialog>
      )}
      {pending?.kind === 'suspend' && (
        <Dialog
          title={a.suspendTitle(pending.tenant.name)}
          confirmLabel={a.suspend}
          busy={action.isPending}
          danger
          onConfirm={() => action.mutate(pending)}
          onCancel={() => setPending(null)}
        >
          <p>{a.suspendBody}</p>
          <label className="flex flex-col gap-1">
            <span className="font-semibold">{a.reason}</span>
            <textarea
              data-testid="admin-tenant-suspend-reason"
              className="field"
              rows={3}
              maxLength={500}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </label>
        </Dialog>
      )}
      {pending?.kind === 'delete' && (
        <Dialog
          title={a.deleteTitle(pending.tenant.name)}
          confirmLabel={a.remove}
          busy={action.isPending}
          danger
          onConfirm={() => action.mutate(pending)}
          onCancel={() => setPending(null)}
        >
          <p>{a.deleteBody}</p>
        </Dialog>
      )}
    </>
  );
}
