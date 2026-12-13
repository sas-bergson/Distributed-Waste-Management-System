/**
 * Settings for the 13/TEST suite. Every value can be overridden with an
 * environment variable, so the same tests run on a laptop, in CI, or
 * against Docker Compose.
 */
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, '../../..');

/** Where the gateway under test is listening (Compose publishes 8080). */
export const GATEWAY_URL = (process.env.GATEWAY_URL ?? 'http://localhost:8080').replace(/\/$/, '');

/** Feature 13 routes, as named in docs/api/gateway-password-reset.yaml. */
export const RESET_REQUEST_PATH = process.env.RESET_REQUEST_PATH ?? '/api/v1/auth/password-reset/request';
export const RESET_CONFIRM_PATH = process.env.RESET_CONFIRM_PATH ?? '/api/v1/auth/password-reset/confirm';

/** Feature 11 route, used to create the citizens these tests reset. */
export const REGISTER_PATH = process.env.REGISTER_PATH ?? '/api/v1/auth/register';

/**
 * Feature 12 routes, used only by the cross-feature file.
 * PR #98 serves them at /auth/*; ADR-0001 names /api/v1/auth/*.
 * Same default as the 12/TEST suite (tests/e2e/auth-jwt) so both agree.
 */
export const AUTH_PREFIX = process.env.AUTH_PREFIX ?? '/auth';

/** The OpenAPI contract the suite validates every response against. */
export const SPEC_PATH = process.env.SPEC_PATH ?? path.join(repoRoot, 'docs/api/gateway-password-reset.yaml');

/** Fixtures, kept where CONTRIBUTING asks: tests/fixtures/<feature>/. */
export const FIXTURES_DIR = path.join(repoRoot, 'tests/fixtures/pw-reset');

/**
 * Database the gateway's auth tables live in. The suite needs it for one
 * reason: the raw reset token is only ever sent to the citizen (by email),
 * never returned over HTTP. To test the confirm step, the suite stores a
 * token it knows, hashed with SHA-256 exactly as the spec says the gateway
 * stores it. See README.md, "Why the suite touches the database".
 */
export const DATABASE_URL =
  process.env.PW_RESET_DATABASE_URL ??
  process.env.AUTH_DATABASE_URL ??
  'postgresql://dwms:change-me-local-dev-only@localhost:5432/dwms';

/** Table and column names of the Feature 11/13 migrations. */
export const DB = {
  citizenTable: process.env.CITIZEN_TABLE ?? 'citizens',
  tokenTable: process.env.RESET_TOKEN_TABLE ?? 'password_reset_tokens',
} as const;

/** Values fixed by the spec. */
export const SPEC = {
  tokenTtlMinutes: 15,
  requestMessage: 'If an account with that email exists, password reset instructions have been sent.',
  invalidTokenCode: 'INVALID_RESET_TOKEN',
} as const;

/** One id per run, so reruns never collide with accounts from a previous run. */
export const RUN_ID = process.env.E2E_RUN_ID ?? `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
