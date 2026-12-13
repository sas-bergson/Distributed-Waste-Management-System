import { defineConfig } from 'vitest/config';

// `pnpm test:e2e`: the real suite. Talks to a running gateway over HTTP and
// to its database for fixtures (see README.md).
export default defineConfig({
  test: {
    include: ['*.e2e.test.ts'],
    // Argon2id hashing is slow on purpose; every test makes real HTTP calls.
    testTimeout: 30_000,
    hookTimeout: 30_000,
    // One file at a time: the gateway's rate limiter counts every request,
    // and the cross-feature file changes passwords other files rely on.
    fileParallelism: false,
  },
});
