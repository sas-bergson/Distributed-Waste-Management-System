import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { buckets, roads } from '../../palette';
import { amountSvg, roadSvg } from '../../palette/svg';
import { NO_FILTERS } from './filters';
import { Legend } from './Legend';

it('shows every entry of both dimensions, and hides the one that is unticked', async () => {
  const onChange = vi.fn();
  render(<Legend value={NO_FILTERS} onChange={onChange} />);
  expect(screen.getAllByRole('checkbox')).toHaveLength(buckets.length + roads.length);
  await userEvent.click(screen.getByTestId('filter-bucket-overflow'));
  expect(onChange).toHaveBeenCalledWith({ ...NO_FILTERS, hiddenBuckets: ['overflow'] });
});

it('gives each amount its own shape and each road its own line, without relying on colour', () => {
  const plain = (svg: string) => svg.replace(/#[0-9a-f]{6}/gi, '');
  expect(new Set(buckets.map((b) => plain(amountSvg(b.id)))).size).toBe(buckets.length);
  expect(new Set(roads.map((r) => plain(roadSvg(r.id)))).size).toBe(roads.length);
});

it('takes its colours from the palette file', () => {
  for (const b of buckets) expect(amountSvg(b.id)).toContain(b.outline);
  for (const r of roads) expect(roadSvg(r.id)).toContain(r.stroke);
});
