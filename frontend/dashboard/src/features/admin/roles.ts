/**
 * Who may do what on the admin pages (Feature 42).
 *
 * The gateway enforces every rule; the dashboard applies the same rules so that it never offers
 * an action the server would refuse, and never asks for data the user may not read.
 *
 * Role names are not settled yet (#172, #197): the RBAC contract (#174) uses `operator`, while
 * ADR-0001 and the analytics contract (#149) use `supervisor`. Both are accepted here, at the
 * same level. `platform_admin` stands for the platform-level admin that the tenant contract
 * (#311) needs; rename it here once #197 decides.
 */

export const PLATFORM_ADMIN = 'platform_admin';

/** Roles an admin can give to a member: the `Role` enum of the RBAC contract (#174). */
export const MEMBER_ROLES = ['admin', 'operator', 'field_agent', 'reporter', 'citizen'] as const;

/** Higher means more rights. Unknown roles get no rights at all. */
const RANK: Record<string, number> = {
  [PLATFORM_ADMIN]: 5,
  admin: 4,
  supervisor: 3,
  operator: 3,
  field_agent: 2,
  reporter: 1,
  citizen: 0,
};

export const rankOf = (role: string | null | undefined): number =>
  role != null && role in RANK ? RANK[role]! : -1;

export interface Membership {
  tenant_id: string;
  user_id: string;
  role: string;
  created_at: string;
  updated_at?: string;
}

/** The membership the pages act with: the one with the most rights (first one on a tie). */
export function primaryMembership(items: readonly Membership[]): Membership | null {
  let best: Membership | null = null;
  for (const m of items) if (!best || rankOf(m.role) > rankOf(best.role)) best = m;
  return best;
}

export interface Access {
  /** Read the member list of their district (#174: any member; the dashboard: staff only). */
  viewMembers: boolean;
  /** Change a member's role (#174: admin of that tenant). */
  editMembers: boolean;
  /** Open the districts page (own district for an admin, all for a platform admin). */
  viewTenants: boolean;
  /** Suspend, reactivate and delete districts, and see all of them (#311). */
  manageTenants: boolean;
  /** Read waste-volume analytics (#149: supervisor and admin). */
  viewAnalytics: boolean;
  /** Ask analytics about another district with `tenant_id` (#149: admin only, T10 in #264). */
  pickTenant: boolean;
}

export function accessFor(role: string | null | undefined): Access {
  const rank = rankOf(role);
  return {
    viewMembers: rank >= 3,
    editMembers: rank >= 4,
    viewTenants: rank >= 4,
    manageTenants: role === PLATFORM_ADMIN,
    viewAnalytics: rank >= 3,
    pickTenant: rank >= 4,
  };
}
