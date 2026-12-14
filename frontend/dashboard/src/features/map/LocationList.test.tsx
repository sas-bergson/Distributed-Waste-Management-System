import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import type { WasteLocation } from '../../api/viewport';
import { messages } from '../../i18n/messages';
import { age, byUrgency, LocationList } from './LocationList';

const HOUR = 3600e3;
const now = Date.now();
const loc = (id: string, bucket: WasteLocation['bucket'], hours = 1): WasteLocation => ({
  id,
  lng: 11.5,
  lat: 3.86,
  bucket,
  wasteType: 'mixed',
  road: 'good',
  reportedAt: now - hours * HOUR,
});
afterEach(cleanup);

it('puts the most urgent locations first, then the most recent', () => {
  const list = [
    loc('a', 'low'),
    loc('b', 'unknown'),
    loc('c', 'overflow', 5),
    loc('d', 'overflow'),
  ];
  expect([...list].sort(byUrgency).map((l) => l.id)).toEqual(['d', 'c', 'a', 'b']);
});

it('says how old the last report is, in both languages', () => {
  const { en, fr } = messages;
  expect(age(null, en, now)).toBe('no report');
  expect(age(now - 5 * HOUR, en, now)).toBe('5 h ago');
  expect(age(now - 72 * HOUR, en, now)).toBe('3 days ago');
  expect(age(now - 5 * HOUR, fr, now)).toBe('il y a 5 h');
  expect(age(now - 72 * HOUR, fr, now)).toBe('il y a 3 jours');
});

it('counts the locations and picks one', async () => {
  const onPick = vi.fn();
  const list = [loc('a', 'high'), loc('b', 'overflow'), loc('c', 'unknown'), loc('d', 'low')];
  render(<LocationList locations={list} total={4} selected={null} onPick={onPick} />);
  expect(screen.getByTestId('summary-shown').textContent).toBe('4 shown');
  expect(screen.getByTestId('summary-urgent').textContent).toBe('2 high or overflow');
  expect(screen.getByTestId('summary-stale').textContent).toBe('1 stale');
  await userEvent.click(screen.getByTestId('location-row-c'));
  expect(onPick).toHaveBeenCalledWith(list[2]);
});

it('says when the filters hide every location', () => {
  render(<LocationList locations={[]} total={3} selected={null} onPick={() => {}} />);
  expect(screen.getByTestId('map-state-no-match')).toBeTruthy();
  expect(screen.queryByTestId('location-list')).toBeNull();
});
