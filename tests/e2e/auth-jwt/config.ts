/**
 * Settings for the 12/TEST suite. Everything can be overridden with
 * environment variables, so the same tests run on your laptop, in CI,
 * or against Docker Compose.
 */

/** Where the gateway under test is listening. */
export const GATEWAY_URL = (process.env.GATEWAY_URL ?? 'http://localhost:8080').replace(/\/$/, '');

/**
 * Where the login/refresh/logout routes live.
 * PR #98 serves them at /auth/*, while ADR-0001 names /api/v1/auth/*.
 */
export const AUTH_PREFIX = process.env.AUTH_PREFIX ?? '/auth';

/** Citizen registration (Feature 11). */
export const REGISTER_PATH = process.env.REGISTER_PATH ?? '/api/v1/auth/register';

/**
 * Any route that requires a valid access token (e.g. /api/v1/me).
 * Leave it empty while the gateway has no protected route yet:
 * the token-forgery tests are then skipped, not failed.
 */
export const PROTECTED_PATH = process.env.PROTECTED_PATH ?? '';

/** A LOCAL test account seeded into the dev database. Never a real person. */
export const TEST_EMAIL = process.env.E2E_EMAIL ?? 'e2e.citizen@example.test';
export const TEST_PASSWORD = process.env.E2E_PASSWORD ?? 'E2e-Test-Password-123';

/** The contract these tests check, copied from ADR-0001. */
export const ADR = {
  issuer: 'dwms-auth-service',
  audience: 'dwms-microservices',
  algorithm: 'RS256',
  accessTokenSeconds: 15 * 60,
  roles: ['citizen', 'field_agent', 'supervisor', 'admin'],
  clockToleranceSeconds: 30,
} as const;
