import { defineConfig } from '@playwright/test';

// Reporter app (frontend/reporter, Vite). Override with REPORTER_URL in CI.
const baseURL = process.env.REPORTER_URL ?? 'http://localhost:5173';

export default defineConfig({
  testDir: './reporter',
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL,
    trace: 'retain-on-failure',
    permissions: ['geolocation'],
    geolocation: { latitude: 3.848, longitude: 11.5021 }, // Yaounde
  },
});
