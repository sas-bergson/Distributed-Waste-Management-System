import {
  createRemoteJWKSet,
  jwtVerify,
  type JWTPayload,
} from 'jose';

import { config } from '../config/env.js';

export interface AuthenticatedUser extends JWTPayload {
  sub: string;
  role: string;
  tenant_id: string;
  jti: string;
}

const jwks = createRemoteJWKSet(
  new URL(config.AUTH_JWKS_URL),
);

export async function verifyAccessToken(
  token: string,
): Promise<AuthenticatedUser> {
  const { payload } = await jwtVerify(token, jwks, {
    algorithms: ['RS256'],
    issuer: config.JWT_ISSUER,
    audience: config.JWT_AUDIENCE,
  });

  if (
    typeof payload.sub !== 'string' ||
    typeof payload.role !== 'string' ||
    typeof payload.tenant_id !== 'string' ||
    typeof payload.jti !== 'string' ||
    typeof payload.exp !== 'number'
  ) {
    throw new Error(
      'Malformed JWT: missing mandatory claims.',
    );
  }

  return payload as AuthenticatedUser;
}