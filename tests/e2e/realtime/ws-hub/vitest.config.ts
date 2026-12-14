import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['*.spec.ts'],
    // A refused connection must fail fast, not hang the suite.
    testTimeout: 15_000,
    hookTimeout: 15_000,
    // Tickets and per-user connection limits are shared state: run files one after another.
    fileParallelism: false,
  },
});
