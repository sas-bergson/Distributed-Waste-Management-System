import { describe, expect, it } from 'vitest';
import { districtChoices, KNOWN_DISTRICTS } from './districts';
import { accessFor, PLATFORM_ADMIN, primaryMembership, rankOf, type Membership } from './roles';

const m = (role: string, tenant = 't1'): Membership => ({
  tenant_id: tenant,
  user_id: 'u1',
  role,
  created_at: '2026-12-01T08:00:00Z',
});

describe('accessFor', () => {
  it('gives a platform admin every right', () => {
    expect(accessFor(PLATFORM_ADMIN)).toEqual({
      viewMembers: true,
      editMembers: true,
      viewTenants: true,
      manageTenants: true,
      viewAnalytics: true,
      pickTenant: true,
    });
  });

  it('lets a district admin manage members and their district, but not the lifecycle', () => {
    const a = accessFor('admin');
    expect(a.editMembers && a.viewTenants && a.pickTenant).toBe(true);
    expect(a.manageTenants).toBe(false);
  });

  it.each(['operator', 'supervisor'])('treats %s as the same read-only staff level', (role) => {
    const a = accessFor(role);
    expect(a.viewMembers && a.viewAnalytics).toBe(true);
    expect(a.editMembers || a.viewTenants || a.pickTenant || a.manageTenants).toBe(false);
  });

  it.each(['field_agent', 'reporter', 'citizen', 'someone_new', null, undefined])(
    'gives %s no admin page',
    (role) => {
      expect(Object.values(accessFor(role)).some(Boolean)).toBe(false);
    },
  );
});

describe('primaryMembership', () => {
  it('picks the membership with the most rights', () => {
    expect(primaryMembership([m('operator', 't1'), m('admin', 't2')])?.tenant_id).toBe('t2');
  });

  it('keeps the first one on a tie and returns null when there is none', () => {
    expect(primaryMembership([m('admin', 't1'), m('admin', 't2')])?.tenant_id).toBe('t1');
    expect(primaryMembership([])).toBeNull();
  });

  it('ranks unknown roles below citizen', () => {
    expect(rankOf('mystery')).toBeLessThan(rankOf('citizen'));
  });
});

describe('districtChoices', () => {
  it('keeps the API districts first and adds the known ones it did not return', () => {
    const own = { id: KNOWN_DISTRICTS[0]!.id, name: 'Renamed' };
    const choices = districtChoices([own]);
    expect(choices[0]).toEqual(own);
    expect(choices.map((d) => d.id)).toEqual(KNOWN_DISTRICTS.map((d) => d.id));
  });
});
