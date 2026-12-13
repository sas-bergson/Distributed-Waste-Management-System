/**
 * Pins the parts of the Feature 13 contract the rest of the suite relies on.
 * If IMP changes the spec, this file fails first and names what changed, so
 * TEST is told through a failing check rather than finding out later.
 */
import { describe, expect, it } from 'vitest';

import { RESET_CONFIRM_PATH, RESET_REQUEST_PATH, SPEC_PATH } from './config';
import { loadSpec } from './contract';
import { contract } from './setup';

describe('the Feature 13 OpenAPI contract', () => {
  it('is an OpenAPI 3.1 document', () => {
    expect(loadSpec(SPEC_PATH).openapi).toMatch(/^3\.1\./);
  });

  it('documents exactly 200 and 400 for the request operation', () => {
    expect(contract().documentedStatuses('post', RESET_REQUEST_PATH).sort()).toEqual(['200', '400']);
  });

  it('documents exactly 204, 400 and 401 for the confirm operation', () => {
    expect(contract().documentedStatuses('post', RESET_CONFIRM_PATH).sort()).toEqual(['204', '400', '401']);
  });

  it('describes every error response with the shared error envelope', () => {
    const spec = loadSpec(SPEC_PATH);
    for (const [path, statuses] of [
      [RESET_REQUEST_PATH, ['400']],
      [RESET_CONFIRM_PATH, ['400', '401']],
    ] as const) {
      for (const status of statuses) {
        const schema = spec.paths[path].post.responses[status].content['application/json'].schema;
        expect(schema.$ref, `${path} ${status}`).toBe('#/components/schemas/ErrorEnvelope');
      }
    }
  });

  it('forbids unknown fields in both request bodies', () => {
    const schemas = loadSpec(SPEC_PATH).components!.schemas;
    expect(schemas.PasswordResetRequestInput.additionalProperties).toBe(false);
    expect(schemas.PasswordResetConfirmInput.additionalProperties).toBe(false);
  });
});
