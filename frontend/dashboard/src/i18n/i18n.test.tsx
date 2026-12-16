import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import App from '../App';
import { buckets, roads } from '../palette';
import { I18nProvider, initialLang } from '.';
import { messages } from './messages';

vi.mock('../features/map/MapCanvas', () => ({ default: () => null }));

afterEach(() => {
  cleanup();
  localStorage.clear();
});

it('has a French text for every English one', () => {
  const { en, fr } = messages;
  expect(Object.keys(fr).sort()).toEqual(Object.keys(en).sort());
  expect(Object.keys(fr.wasteTypes).sort()).toEqual(Object.keys(en.wasteTypes).sort());
  for (const b of buckets) expect(fr.bucket?.[b.id]).toBeDefined();
  for (const r of roads) expect(fr.roadLabel?.[r.id]).toBeDefined();
});

it('switches the interface between French and English, and remembers the choice', async () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <I18nProvider initial="fr">
        <App />
      </I18nProvider>
    </QueryClientProvider>,
  );
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Groupe 8 · 40/IMP');
  expect(document.title).toBe('Groupe 8 · 40/IMP · Exploitation · Carte des déchets');
  expect(screen.getByText('Quantité de déchets')).toBeTruthy();
  expect(screen.getByText('Débordement')).toBeTruthy();
  expect(document.documentElement.lang).toBe('fr');

  await userEvent.click(screen.getByTestId('lang-en'));
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Group 8 · 40/IMP');
  expect(document.title).toBe('Group 8 · 40/IMP · Operations · Waste map');
  expect(screen.getByText('Waste amount')).toBeTruthy();
  expect(localStorage.getItem('dwms.lang')).toBe('en');
  expect(initialLang()).toBe('en');
});
