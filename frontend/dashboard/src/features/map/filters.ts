import type { WasteLocation } from '../../api/viewport';
import type { BucketId, RoadId } from '../../palette';

/** Request states of Feature 30. The map only reads them; Feature 41 provides them. */
export type RequestStatus =
  'REQUESTED' | 'ASSIGNED' | 'IN_PROGRESS' | 'COLLECTED' | 'REJECTED' | 'CANCELLED';
export type RequestFilter = '' | 'NONE' | 'REQUESTED' | 'IN_PROGRESS' | 'COLLECTED';

export interface Filters {
  hiddenBuckets: BucketId[];
  hiddenRoads: RoadId[];
  wasteType: string;
  request: RequestFilter;
  /** Maximum age of the last report, in hours. 0 means any. */
  maxAge: number;
  search: string;
}
export const NO_FILTERS: Filters = {
  hiddenBuckets: [],
  hiddenRoads: [],
  wasteType: '',
  request: '',
  maxAge: 0,
  search: '',
};
export const WASTE_TYPES = [
  'household',
  'plastic',
  'organic',
  'construction',
  'electronic',
  'hazardous',
  'mixed',
  'other',
];

/** The request filter groups ASSIGNED with IN_PROGRESS; a rejected or cancelled request counts as none. */
export function stageOf(status: RequestStatus | undefined): Exclude<RequestFilter, ''> {
  if (status === 'ASSIGNED' || status === 'IN_PROGRESS') return 'IN_PROGRESS';
  if (status === 'REQUESTED' || status === 'COLLECTED') return status;
  return 'NONE';
}

/** Applied in the browser, with AND: GET /v1/viewport has no filter parameters. */
export function applyFilters(
  list: WasteLocation[],
  f: Filters,
  requests: ReadonlyMap<string, RequestStatus>,
  now = Date.now(),
): WasteLocation[] {
  const q = f.search.trim().toLowerCase();
  return list.filter(
    (l) =>
      !f.hiddenBuckets.includes(l.bucket) &&
      !f.hiddenRoads.includes(l.road as RoadId) &&
      (!f.wasteType || l.wasteType === f.wasteType) &&
      (!f.request || stageOf(requests.get(l.id)) === f.request) &&
      (!f.maxAge || (l.reportedAt !== null && now - l.reportedAt <= f.maxAge * 3600e3)) &&
      (!q || l.id.toLowerCase().includes(q)),
  );
}

export const toggle = <T>(list: T[], item: T): T[] =>
  list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
