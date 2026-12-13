/**
 * Contract checks: every response the suite receives must be one the
 * OpenAPI spec documents, with a body that validates against the spec's
 * schema. A status code the spec does not list is a contract violation,
 * even if the code "looks right".
 */
import fs from 'node:fs';

import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';
import { parse } from 'yaml';

import type { ApiResponse } from './client';

type OpenApiDoc = {
  openapi: string;
  paths: Record<string, Record<string, { responses: Record<string, any> }>>;
  components?: Record<string, any>;
};

export class ContractError extends Error {}

export function loadSpec(specPath: string): OpenApiDoc {
  if (!fs.existsSync(specPath)) {
    throw new ContractError(
      `OpenAPI spec not found at ${specPath}. Feature 13 IMP publishes it as ` +
        'docs/api/gateway-password-reset.yaml; the suite cannot validate responses until it is on this branch.',
    );
  }
  return parse(fs.readFileSync(specPath, 'utf8')) as OpenApiDoc;
}

export function createContract(spec: OpenApiDoc) {
  const ajv = new Ajv2020({ allErrors: true, strict: false });
  addFormats(ajv);
  // OpenAPI-only format: documents intent, constrains nothing.
  ajv.addFormat('password', true);

  const validators = new Map<string, (data: unknown) => boolean>();

  function documentedStatuses(method: string, path: string): string[] {
    const operation = spec.paths?.[path]?.[method.toLowerCase()];
    if (!operation) {
      throw new ContractError(`The spec has no operation ${method.toUpperCase()} ${path}.`);
    }
    return Object.keys(operation.responses);
  }

  function validatorFor(method: string, path: string, status: string, schema: object) {
    const key = `${method} ${path} ${status}`;
    let validate = validators.get(key);
    if (!validate) {
      validate = ajv.compile({ ...schema, components: spec.components });
      validators.set(key, validate);
    }
    return validate as ((data: unknown) => boolean) & { errors?: unknown };
  }

  /**
   * Throws a ContractError describing exactly what is wrong if `res` is not
   * a response the spec allows for `method path`.
   */
  function assertMatches(res: ApiResponse, method: string, path: string): void {
    const status = String(res.status);
    const statuses = documentedStatuses(method, path);
    if (!statuses.includes(status)) {
      throw new ContractError(
        `${method.toUpperCase()} ${path} returned ${status}, which the spec does not document ` +
          `(documented: ${statuses.join(', ')}). Body: ${res.rawBody.slice(0, 300)}`,
      );
    }

    const documented = spec.paths[path][method.toLowerCase()].responses[status];
    const schema = documented?.content?.['application/json']?.schema;

    if (!schema) {
      // No documented body (e.g. 204): the response must not carry one.
      if (res.rawBody.length > 0) {
        throw new ContractError(
          `${method.toUpperCase()} ${path} ${status} must have no body, got: ${res.rawBody.slice(0, 300)}`,
        );
      }
      return;
    }

    const contentType = res.headers.get('content-type') ?? '';
    if (!contentType.includes('application/json')) {
      throw new ContractError(
        `${method.toUpperCase()} ${path} ${status} must be application/json, got "${contentType}".`,
      );
    }

    const validate = validatorFor(method, path, status, schema);
    if (!validate(res.body)) {
      throw new ContractError(
        `${method.toUpperCase()} ${path} ${status} body does not match the spec: ` +
          `${JSON.stringify(validate.errors)}. Body: ${res.rawBody.slice(0, 300)}`,
      );
    }
  }

  return { assertMatches, documentedStatuses };
}

export type Contract = ReturnType<typeof createContract>;
