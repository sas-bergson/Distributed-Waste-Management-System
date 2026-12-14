/**
 * Shared contract & fixtures for Feature 42: Admin & analytics UI (operations dashboard).
 *
 * Derived from:
 * - .github/doc/api/gateway.yaml (Feature 16 RBAC & membership, PR #174): memberships, roles,
 *   authorization rules ("list: any member; add/change/remove: admin of that tenant")
 * - docs/api/analytics.yaml (Feature 45, PR #149): volume summary, `tenant_id` admin-only
 * - docs/api/common/tenant-guard.yaml (Feature 17, PR #264): G1, G4, G7, T10
 * - services/map/style/palette.json (Feature 25, PR #243): amount bucket ids
 * - docs/api/tenants.yaml v0.2.0 (Feature 15, PR #311): tenant list, metadata update, suspend,
 *   reactivate, soft-delete, platform-admin scope
 *
 * Where contracts disagree or are missing, the choice is marked `PENDING`.
 */

// ---------------------------------------------------------------------------
// Endpoints
// ---------------------------------------------------------------------------

export const API = {
  /** #174, server `/v1/api`: the caller's own memberships (tenant + role). */
  myMemberships: '/v1/api/me/memberships',
  /** #174: list / add members of one tenant. */
  members: (tenantId: string) => `/v1/api/tenants/${tenantId}/members`,
  /** #174: read / change role / remove one member. */
  member: (tenantId: string, userId: string) => `/v1/api/tenants/${tenantId}/members/${userId}`,
  /** #149. Note the different prefix (`/api/v1`), raised as a known gap. */
  volumeSummary: '/api/v1/analytics/volume/summary',
  /** #311, server `/v1/api`: tenants the caller may see (all for a platform admin). */
  tenants: '/v1/api/tenants',
  /** #311: read / update metadata / soft-delete one tenant. */
  tenant: (tenantId: string) => `/v1/api/tenants/${tenantId}`,
  /** #311: lifecycle transitions, one operation each. */
  suspend: (tenantId: string) => `/v1/api/tenants/${tenantId}/suspend`,
  reactivate: (tenantId: string) => `/v1/api/tenants/${tenantId}/reactivate`,
} as const;

/**
 * PENDING: dashboard routes are not specified anywhere yet. 42/IMP (@Yemel-art, @Darylgabin)
 * should confirm or change these two paths.
 */
export const ROUTES = {
  members: '/admin/members',
  analytics: '/admin/analytics',
  tenants: '/admin/tenants',
} as const;

/** URL matcher for `page.route`: exact path, any host or query. */
export const onPath =
  (path: string) =>
  (url: URL): boolean =>
    url.pathname === path;

/** URL matcher for every path under a prefix. */
export const underPath =
  (prefix: string) =>
  (url: URL): boolean =>
    url.pathname.startsWith(prefix);

// ---------------------------------------------------------------------------
// Roles and memberships (#174)
// ---------------------------------------------------------------------------

/**
 * PENDING (#197): RBAC (#174) uses admin/operator/field_agent/reporter/citizen, while
 * Requests (#178) and Analytics (#149) use `supervisor`. These tests use the #174 names and
 * treat `operator` as the supervisor-level role.
 */
export type Role = 'admin' | 'operator' | 'field_agent' | 'reporter' | 'citizen';

/**
 * PENDING (#197, raised on #311): the tenant contract needs "platform-level admin privileges"
 * for list-all / suspend / reactivate / delete, but #174 has no such role yet. These tests
 * model it as a membership role named `platform_admin`; rename here once #197 decides.
 */
export const PLATFORM_ADMIN = 'platform_admin' as const;
export type MeRole = Role | typeof PLATFORM_ADMIN;

export interface Membership {
  tenant_id: string;
  user_id: string;
  role: MeRole;
  created_at: string;
  updated_at?: string;
}

/** #174 uniform error envelope. */
export interface ErrorEnvelope {
  error: { code: string; message: string; request_id: string };
}

// ---------------------------------------------------------------------------
// Tenants (#311)
// ---------------------------------------------------------------------------

/** `active` -> `suspended` -> `deleted`; `suspended` -> `active` via reactivate. */
export type TenantStatus = 'active' | 'suspended' | 'deleted';

export interface Tenant {
  id: string;
  name: string;
  slug: string;
  status: TenantStatus;
  suspended_reason?: string | null;
  metadata?: Record<string, unknown>;
  created_at: string;
  updated_at?: string;
}

// ---------------------------------------------------------------------------
// Analytics (#149)
// ---------------------------------------------------------------------------

/** Palette bucket ids (#243). `unknown` exists for locations only. */
export const BUCKETS = ['empty', 'low', 'moderate', 'high', 'overflow', 'unknown'] as const;
export type Bucket = (typeof BUCKETS)[number];

export interface VolumeSummary {
  tenant_id: string;
  from: string;
  to: string;
  data_as_of: string;
  locations: { total: number; by_bucket: Record<Bucket, number> };
  reports: { total: number; by_bucket: Record<Exclude<Bucket, 'unknown'>, number> };
  overflow_share: number;
}

// ---------------------------------------------------------------------------
// Selectors (data-testid contract for 42/IMP)
// ---------------------------------------------------------------------------

export const SELECTORS = {
  accessDenied: '[data-testid="admin-access-denied"]',
  membersTable: '[data-testid="admin-members-table"]',
  memberRows: '[data-testid^="admin-member-row-"]',
  memberRow: (userId: string) => `[data-testid="admin-member-row-${userId}"]`,
  memberRole: (userId: string) => `[data-testid="admin-member-role-${userId}"]`,
  roleSelect: (userId: string) => `[data-testid="admin-member-role-select-${userId}"]`,
  errorBanner: '[data-testid="admin-error"]',
  summaryPanel: '[data-testid="analytics-summary"]',
  bucketCount: (bucket: Bucket) => `[data-testid="analytics-locations-${bucket}"]`,
  overflowShare: '[data-testid="analytics-overflow-share"]',
  dataAsOf: '[data-testid="analytics-data-as-of"]',
  tenantPicker: '[data-testid="analytics-tenant-picker"]',
  retryButton: '[data-testid="analytics-retry"]',
  tenantsTable: '[data-testid="admin-tenants-table"]',
  tenantRows: '[data-testid^="admin-tenant-row-"]',
  tenantRow: (id: string) => `[data-testid="admin-tenant-row-${id}"]`,
  tenantStatus: (id: string) => `[data-testid="admin-tenant-status-${id}"]`,
  tenantEdit: (id: string) => `[data-testid="admin-tenant-edit-${id}"]`,
  tenantSuspend: (id: string) => `[data-testid="admin-tenant-suspend-${id}"]`,
  tenantReactivate: (id: string) => `[data-testid="admin-tenant-reactivate-${id}"]`,
  tenantDelete: (id: string) => `[data-testid="admin-tenant-delete-${id}"]`,
  tenantNameInput: '[data-testid="admin-tenant-name-input"]',
  suspendReasonInput: '[data-testid="admin-tenant-suspend-reason"]',
  confirmButton: '[data-testid="admin-confirm"]',
} as const;

// ---------------------------------------------------------------------------
// Fixtures (fictional identifiers)
// ---------------------------------------------------------------------------

export const TENANT_A = '11111111-aaaa-4aaa-8aaa-000000000001';
export const TENANT_B = '22222222-bbbb-4bbb-8bbb-000000000002';

export const ME = '33333333-cccc-4ccc-8ccc-000000000001';

export const TENANTS: Tenant[] = [
  {
    id: TENANT_A,
    name: 'Douala 1',
    slug: 'douala-1',
    status: 'active',
    suspended_reason: null,
    created_at: '2026-11-20T08:00:00Z',
  },
  {
    id: TENANT_B,
    name: 'Douala 2',
    slug: 'douala-2',
    status: 'active',
    suspended_reason: null,
    created_at: '2026-11-21T08:00:00Z',
  },
];

export const membership = (role: MeRole, tenant = TENANT_A): Membership => ({
  tenant_id: tenant,
  user_id: ME,
  role,
  created_at: '2026-12-01T08:00:00Z',
});

export const MEMBERS_TENANT_A: Membership[] = [
  { tenant_id: TENANT_A, user_id: ME, role: 'admin', created_at: '2026-12-01T08:00:00Z' },
  {
    tenant_id: TENANT_A,
    user_id: '33333333-cccc-4ccc-8ccc-000000000002',
    role: 'operator',
    created_at: '2026-12-02T08:00:00Z',
  },
  {
    tenant_id: TENANT_A,
    user_id: '33333333-cccc-4ccc-8ccc-000000000003',
    role: 'field_agent',
    created_at: '2026-12-03T08:00:00Z',
  },
];

export const SUMMARY_TENANT_A: VolumeSummary = {
  tenant_id: TENANT_A,
  from: '2026-11-01T00:00:00Z',
  to: '2026-12-01T00:00:00Z',
  data_as_of: '2026-11-30T23:58:12Z',
  locations: {
    total: 412,
    by_bucket: { empty: 60, low: 98, moderate: 121, high: 84, overflow: 31, unknown: 18 },
  },
  reports: {
    total: 1530,
    by_bucket: { empty: 210, low: 402, moderate: 488, high: 301, overflow: 129 },
  },
  overflow_share: 0.075,
};
