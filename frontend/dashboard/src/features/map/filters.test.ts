import { expect, it } from 'vitest';
import type { WasteLocation } from '../../api/viewport';
import {
  applyFilters,
  NO_FILTERS,
  stageOf,
  toggle,
  type Filters,
  type RequestStatus,
} from './filters';

const HOUR = 3600e3;
const now = 1000 * HOUR;
const loc = (id: string, over: Partial<WasteLocation> = {}): WasteLocation => ({
  id,
  lng: 0,
  lat: 0,
  bucket: 'low',
  wasteType: 'mixed',
  road: 'good',
  reportedAt: now - HOUR,
  ...over,
});
const list = [
  loc('a', { bucket: 'overflow', road: 'impassable' }),
  loc('b', { bucket: 'high', road: 'impassable' }),
  loc('c', { bucket: 'high', wasteType: 'plastic' }),
  loc('d', { reportedAt: now - 30 * HOUR }),
];
const requests = new Map<string, RequestStatus>([
  ['c', 'ASSIGNED'],
  ['d', 'CANCELLED'],
]);
const run = (f: Partial<Filters>) =>
  applyFilters(list, { ...NO_FILTERS, ...f }, requests, now).map((l) => l.id);

it('shows everything with no filter', () => {
  expect(run({})).toEqual(['a', 'b', 'c', 'd']);
});
it('combines both dimensions with AND: high or overflow, on an impassable road', () => {
  expect(
    run({
      hiddenBuckets: ['empty', 'low', 'moderate', 'unknown'],
      hiddenRoads: ['good', 'degraded', 'unpaved'],
    }),
  ).toEqual(['a', 'b']);
});
it('filters by waste type, request state, report age and id', () => {
  expect(run({ wasteType: 'plastic' })).toEqual(['c']);
  expect(run({ request: 'IN_PROGRESS' })).toEqual(['c']);
  expect(run({ request: 'NONE' })).toEqual(['a', 'b', 'd']);
  expect(run({ maxAge: 24 })).toEqual(['a', 'b', 'c']);
  expect(run({ search: ' D ' })).toEqual(['d']);
});
it('groups ASSIGNED with IN_PROGRESS and treats a cancelled request as none', () => {
  expect(stageOf('ASSIGNED')).toBe('IN_PROGRESS');
  expect(stageOf('CANCELLED')).toBe('NONE');
  expect(stageOf(undefined)).toBe('NONE');
});
it('toggles an entry of the legend', () => {
  expect(toggle(['a'], 'b')).toEqual(['a', 'b']);
  expect(toggle(['a', 'b'], 'a')).toEqual(['b']);
});
