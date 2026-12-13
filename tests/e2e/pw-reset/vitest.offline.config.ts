import { defineConfig } from 'vitest/config';

// `pnpm test` (the script CI runs on every PR): checks the test helpers
// themselves. Needs no gateway and no database, so CI stays meaningful
// on branches where the gateway is not running.
export default defineConfig({
  test: {
    include: ['test/offline/**/*.test.ts'],
  },
});
