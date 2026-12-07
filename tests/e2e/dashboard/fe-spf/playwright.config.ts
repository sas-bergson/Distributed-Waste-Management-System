import { defineConfig } from '@playwright/test';

declare const process: { env: Record<string, string | undefined> };

// Operations Dashboard (frontend/dashboard, Vite). Override with DASHBOARD_URL in CI.
const baseURL = process.env.DASHBOARD_URL ?? 'http://localhost:5174';

export default defineConfig({
  testDir: '.',
  testMatch: '*.spec.ts',
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL,
    trace: 'retain-on-failure',
    viewport: { width: 1440, height: 900 },
  },
});
