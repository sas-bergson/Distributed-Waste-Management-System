/**
 * Gateway side of the tenant guard (Feature 17, rules G1 and G2).
 * Contract: docs/api/common/tenant-guard.yaml
 *
 * G1  Remove any client-sent X-Tenant-Id / X-User-Id before routing:
 *     a client can never choose its own tenant or identity.
 * G2  After the access token is verified, set X-Tenant-Id = tenant_id claim,
 *     X-User-Id = sub claim, and X-Request-Id (new ULID if absent).
 *
 * Framework-free: works on a plain Node headers object, so it can be called from a
 * Fastify hook (see registerTenantGuard) or any proxy. Header names are compared
 * case-insensitively, as HTTP requires.
 */
import { randomBytes } from 'node:crypto';

export type Headers = Record<string, string | string[] | undefined>;

export interface VerifiedClaims {
  sub: string;
  tenant_id: string;
}

export const TRUSTED_IDENTITY_HEADERS = ['x-tenant-id', 'x-user-id'] as const;

export class GuardError extends Error {
  constructor(
    readonly statusCode: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'GuardError';
  }
}

/** G1: delete every client-sent identity header, whatever its letter case. Returns the names removed. */
export function stripClientIdentity(headers: Headers): string[] {
  const removed: string[] = [];
  for (const name of Object.keys(headers)) {
    if ((TRUSTED_IDENTITY_HEADERS as readonly string[]).includes(name.toLowerCase())) {
      delete headers[name];
      removed.push(name);
    }
  }
  return removed;
}

/** G2: set the trusted headers from verified claims. Must run after stripClientIdentity. */
export function injectTrustedIdentity(headers: Headers, claims: VerifiedClaims): string {
  if (!nonEmpty(claims.sub) || !nonEmpty(claims.tenant_id)) {
    throw new GuardError(401, 'unauthorized', 'The access token is missing sub or tenant_id.');
  }
  headers['x-tenant-id'] = claims.tenant_id;
  headers['x-user-id'] = claims.sub;
  const existing = headers['x-request-id'];
  const requestId = typeof existing === 'string' && nonEmpty(existing) ? existing : newUlid();
  headers['x-request-id'] = requestId;
  return requestId;
}

/** Extract the bearer token, or throw 401. */
export function bearerToken(headers: Headers): string {
  const value = headers['authorization'];
  const raw = Array.isArray(value) ? undefined : value;
  const match = raw?.match(/^\s*bearer\s+(\S+)\s*$/i);
  if (!match) {
    throw new GuardError(401, 'unauthorized', 'A valid access token is required.');
  }
  return match[1];
}

/**
 * The whole gateway step for one request: strip, verify, inject.
 * Stripping happens first and unconditionally, so even a request that later fails
 * authentication never carries a client-chosen tenant onward.
 */
export async function guardRequest(
  headers: Headers,
  verify: (token: string) => Promise<VerifiedClaims>,
): Promise<{ claims: VerifiedClaims; requestId: string; strippedHeaders: string[] }> {
  const strippedHeaders = stripClientIdentity(headers);
  const token = bearerToken(headers);
  let claims: VerifiedClaims;
  try {
    claims = await verify(token);
  } catch (err) {
    if (err instanceof GuardError) throw err;
    throw new GuardError(401, 'unauthorized', 'Invalid access token.');
  }
  const requestId = injectTrustedIdentity(headers, claims);
  return { claims, requestId, strippedHeaders };
}

/** The DWMS error envelope for a refused request. */
export function errorEnvelope(err: GuardError, requestId: string) {
  return { error: { code: err.code, message: err.message, request_id: requestId } };
}

/** Minimal shape of a Fastify instance, so this file needs no Fastify dependency. */
interface HookApp {
  addHook(
    name: 'onRequest',
    hook: (
      request: { headers: Headers; url: string },
      reply: { code(status: number): { header(n: string, v: string): unknown; send(body: unknown): unknown } },
    ) => Promise<unknown>,
  ): unknown;
}

/**
 * Register the guard on the gateway (Fastify). `publicPaths` skip authentication
 * (e.g. /healthz, /.well-known/jwks.json, /v1/api/auth/login) — but identity headers
 * are still stripped on them.
 */
export function registerTenantGuard(
  app: HookApp,
  verify: (token: string) => Promise<VerifiedClaims>,
  publicPaths: readonly string[] = ['/healthz', '/.well-known/jwks.json'],
): void {
  app.addHook('onRequest', async (request, reply) => {
    const path = request.url.split('?')[0];
    if (publicPaths.includes(path)) {
      stripClientIdentity(request.headers);
      return;
    }
    try {
      await guardRequest(request.headers, verify);
    } catch (err) {
      const guardErr =
        err instanceof GuardError ? err : new GuardError(401, 'unauthorized', 'Invalid access token.');
      const existing = request.headers['x-request-id'];
      const requestId = typeof existing === 'string' && nonEmpty(existing) ? existing : newUlid();
      const r = reply.code(guardErr.statusCode);
      r.header('x-request-id', requestId);
      r.header('cache-control', 'no-store');
      if (guardErr.statusCode === 401) r.header('www-authenticate', 'Bearer');
      return r.send(errorEnvelope(guardErr, requestId));
    }
  });
}

const ULID_ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
export const ULID_PATTERN = /^[0-9A-HJKMNP-TV-Z]{26}$/;

/**
 * A ULID (rule G2): 26 Crockford base32 characters, 48 bits of milliseconds since the
 * epoch then 80 random bits. Same format as dwms_tenancy.ids.new_ulid on the service side.
 */
export function newUlid(nowMs: number = Date.now()): string {
  if (!Number.isInteger(nowMs) || nowMs < 0 || nowMs >= 2 ** 48) {
    throw new RangeError('timestamp out of ULID range');
  }
  let value = (BigInt(nowMs) << 80n) | BigInt('0x' + randomBytes(10).toString('hex'));
  let out = '';
  for (let i = 0; i < 26; i++) {
    out = ULID_ALPHABET[Number(value & 31n)] + out;
    value >>= 5n;
  }
  return out;
}

function nonEmpty(value: string | undefined): value is string {
  return typeof value === 'string' && value.trim().length > 0;
}
