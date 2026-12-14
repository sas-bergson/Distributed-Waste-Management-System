import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['**/*.e2e.test.ts'],
    // Each test makes real HTTP calls, and Argon2/bcrypt are slow on purpose.
    testTimeout: 20_000,
    hookTimeout: 20_000,
    // The gateway's rate limiter counts every request we send,
    // so run the files one after another instead of all at once.
    fileParallelism: false,
  },
});
