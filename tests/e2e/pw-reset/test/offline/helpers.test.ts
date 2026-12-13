/**
 * Offline checks of the suite's own helpers (run by `pnpm test` in CI).
 * A contract checker that accepted everything would make every e2e test
 * pass with bugs, so the checker itself is tested against known cases.
 */
import { describe, expect, it } from 'vitest';

import type { ApiResponse } from '../../client';
import { ContractError, createContract } from '../../contract';
import { fillPlaceholders } from '../../setup';
import { newRawToken, sha256Hex } from '../../tokens';

const spec = {
  openapi: '3.1.0',
  paths: {
    '/thing': {
      post: {
        responses: {
          '200': {
            content: {
              'application/json': {
                schema: {
                  type: 'object',
                  required: ['message'],
                  properties: { message: { type: 'string' } },
                },
              },
            },
          },
          '204': { description: 'No body' },
          '400': { content: { 'application/json': { schema: { $ref: '#/components/schemas/ErrorEnvelope' } } } },
        },
      },
    },
  },
  components: {
    schemas: {
      ErrorEnvelope: {
        type: 'object',
        required: ['error'],
        properties: {
          error: {
            type: 'object',
            required: ['code', 'message'],
            properties: { code: { type: 'string' }, message: { type: 'string' } },
          },
        },
      },
    },
  },
};

function response(status: number, body: unknown, contentType = 'application/json'): ApiResponse {
  const rawBody = body === undefined ? '' : JSON.stringify(body);
  return {
    status,
    body: body ?? null,
    rawBody,
    headers: new Headers(rawBody ? { 'content-type': contentType } : {}),
  };
}

describe('contract checker', () => {
  const c = createContract(spec);

  it('accepts a documented status with a matching body', () => {
    expect(() => c.assertMatches(response(200, { message: 'ok' }), 'post', '/thing')).not.toThrow();
  });

  it('accepts an error that follows the envelope ($ref resolved)', () => {
    const body = { error: { code: 'VALIDATION_ERROR', message: 'bad' } };
    expect(() => c.assertMatches(response(400, body), 'post', '/thing')).not.toThrow();
  });

  it('rejects a status the spec does not document', () => {
    expect(() => c.assertMatches(response(500, { message: 'x' }), 'post', '/thing')).toThrow(ContractError);
  });

  it('rejects a body that breaks the schema', () => {
    expect(() => c.assertMatches(response(200, { msg: 'ok' }), 'post', '/thing')).toThrow(/does not match/);
  });

  it('rejects an error in the old flat format', () => {
    const flat = { error: 'VALIDATION_ERROR', message: 'bad' };
    expect(() => c.assertMatches(response(400, flat), 'post', '/thing')).toThrow(ContractError);
  });

  it('rejects a body on a response documented without one (204)', () => {
    expect(() => c.assertMatches(response(204, { ok: true }), 'post', '/thing')).toThrow(/no body/);
  });

  it('rejects a JSON-looking body sent with the wrong content type', () => {
    expect(() => c.assertMatches(response(200, { message: 'ok' }, 'text/plain'), 'post', '/thing')).toThrow(
      /application\/json/,
    );
  });

  it('rejects an operation the spec does not have', () => {
    expect(() => c.assertMatches(response(200, {}), 'get', '/thing')).toThrow(/no operation/);
  });
});

describe('token helpers', () => {
  it('hashes with SHA-256 (known vector, also the example token in the spec)', () => {
    expect(sha256Hex('test')).toBe('9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08');
  });

  it('makes 64-character hex tokens that do not repeat', () => {
    const tokens = new Set(Array.from({ length: 100 }, newRawToken));
    expect(tokens.size).toBe(100);
    for (const token of tokens) expect(token).toMatch(/^[0-9a-f]{64}$/);
  });
});

describe('fixture placeholders', () => {
  it('replaces placeholders at any depth and leaves other values alone', () => {
    const filled = fillPlaceholders(
      { token: '<VALID_TOKEN>', nested: ['<129_CHARS>', 'keep'], n: 1 },
      'abc',
    ) as { token: string; nested: string[]; n: number };
    expect(filled.token).toBe('abc');
    expect(filled.nested[0]).toHaveLength(129);
    expect(filled.nested[1]).toBe('keep');
    expect(filled.n).toBe(1);
  });
});
