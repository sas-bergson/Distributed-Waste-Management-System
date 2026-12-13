/**
 * Shared setup: the contract, test citizens, and fixture loading.
 */
import fs from 'node:fs';
import path from 'node:path';

import { register } from './client';
import { FIXTURES_DIR, RUN_ID, SPEC_PATH } from './config';
import { createContract, loadSpec } from './contract';
import { citizenIdByEmail } from './db';

export const contract = () => createContract(loadSpec(SPEC_PATH));

export interface TestCitizen {
  email: string;
  password: string;
  citizenId: string;
}

let counter = 0;

/**
 * Registers a fresh citizen through Feature 11 (the dependency of Feature 13)
 * and returns its credentials and database id. Fails loudly if registration
 * itself is broken, so a Feature 11 problem is never reported as a Feature 13 one.
 */
export async function newCitizen(label: string): Promise<TestCitizen> {
  counter += 1;
  const email = `pwreset.${label}.${RUN_ID}.${counter}@example.test`;
  const password = `Old-Passw0rd-${RUN_ID}`;
  const res = await register('Password Reset Test Citizen', email, password);
  if (res.status !== 201) {
    throw new Error(
      `Setup failed: Feature 11 registration returned ${res.status} (${res.rawBody.slice(0, 200)}). ` +
        'Feature 13 cannot be tested without a registered citizen.',
    );
  }
  return { email, password, citizenId: await citizenIdByEmail(email) };
}

export interface BodyCase {
  name: string;
  body?: unknown;
  rawBody?: string;
  contentType?: string;
}

export function loadFixture(file: string): { cases: BodyCase[]; rawCases?: BodyCase[] } {
  return JSON.parse(fs.readFileSync(path.join(FIXTURES_DIR, file), 'utf8'));
}

/** Replaces fixture placeholders (see tests/fixtures/pw-reset/README.md). */
export function fillPlaceholders(value: unknown, validToken: string): unknown {
  if (typeof value === 'string') {
    if (value === '<VALID_TOKEN>') return validToken;
    if (value === '<129_CHARS>') return 'a'.repeat(129);
    return value;
  }
  if (Array.isArray(value)) return value.map((item) => fillPlaceholders(item, validToken));
  if (value && typeof value === 'object') {
    return Object.fromEntries(
      Object.entries(value).map(([key, item]) => [key, fillPlaceholders(item, validToken)]),
    );
  }
  return value;
}
