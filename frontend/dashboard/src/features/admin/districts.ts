/**
 * Districts the analytics picker offers when the district list cannot be read.
 *
 * A platform admin gets every district from `GET /v1/api/tenants` (#311). A district admin only
 * gets their own there, yet analytics lets an admin read another district (`tenant_id`, #149;
 * T10 in #264). Until the contracts give district admins a way to list districts, the picker
 * adds these known districts. They are the fictional development districts used by the mock
 * back end and the Feature 42 E2E fixtures (#305); replace them with the seeded districts of
 * Feature 15 once it is merged.
 */
export interface District {
  id: string;
  name: string;
}

export const KNOWN_DISTRICTS: readonly District[] = [
  { id: '11111111-aaaa-4aaa-8aaa-000000000001', name: 'Douala 1' },
  { id: '22222222-bbbb-4bbb-8bbb-000000000002', name: 'Douala 2' },
];

/** Districts from the API first, then any known district the API did not return. */
export function districtChoices(fromApi: readonly District[]): District[] {
  const seen = new Set(fromApi.map((d) => d.id));
  return [...fromApi, ...KNOWN_DISTRICTS.filter((d) => !seen.has(d.id))];
}
