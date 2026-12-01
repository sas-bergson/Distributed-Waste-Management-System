import crypto from 'node:crypto';
import { SignJWT, jwtVerify, type JWTPayload } from 'jose';
import { env } from '../config/env.js';
import { getKeyMaterial } from '../config/keys.js';

export interface AccessTokenClaims extends JWTPayload {
  sub: string;
  role: string;
  tenant_id: string;
}

export class TokenService {
  /**
   * Signs an RS256 Access Token containing mandatory DWMS claims (ADR-0001):
   * sub, role, tenant_id, iss ("dwms-auth-service"), aud ("dwms-microservices"),
   * iat, exp, and header kid.
   */
  async signAccessToken(params: {
    userId: string;
    role: string;
    tenantId: string;
  }): Promise<{ token: string; expiresIn: number }> {
    const { privateKey, kid } = await getKeyMaterial();
    const expiresInSeconds = env.JWT_ACCESS_TOKEN_TTL_MINUTES * 60;

    const token = await new SignJWT({
      role: params.role,
      tenant_id: params.tenantId,
    })
      .setProtectedHeader({ alg: env.JWT_ALGORITHM, kid, typ: 'JWT' })
      .setSubject(params.userId)
      .setIssuer(env.JWT_ISSUER)
      .setAudience(env.JWT_AUDIENCE)
      .setIssuedAt()
      .setExpirationTime(`${expiresInSeconds}s`)
      .sign(privateKey);

    return { token, expiresIn: expiresInSeconds };
  }

  /**
   * Verifies an RS256 Access Token using the public key and validates
   * issuer, audience, and presence of mandatory claims (sub, role, tenant_id, exp).
   */
  async verifyAccessToken(token: string): Promise<AccessTokenClaims> {
    const { publicKey } = await getKeyMaterial();
    const { payload } = await jwtVerify(token, publicKey, {
      algorithms: [env.JWT_ALGORITHM],
      issuer: env.JWT_ISSUER,
      audience: env.JWT_AUDIENCE,
    });

    if (
      typeof payload.sub !== 'string' ||
      typeof payload.role !== 'string' ||
      typeof payload.tenant_id !== 'string' ||
      typeof payload.exp !== 'number'
    ) {
      throw new Error('Malformed JWT: missing mandatory claims (sub, role, tenant_id, exp)');
    }

    return payload as AccessTokenClaims;
  }

  /**
   * Generates a cryptographically strong opaque refresh token (256 bits)
   * and returns both the raw token (sent to client) and its SHA-256 hex digest (stored in DB).
   */
  generateRefreshToken(): { rawToken: string; tokenHash: string } {
    const rawToken = crypto.randomBytes(32).toString('base64url');
    const tokenHash = this.hashRefreshToken(rawToken);
    return { rawToken, tokenHash };
  }

  hashRefreshToken(rawToken: string): string {
    return crypto.createHash('sha256').update(rawToken, 'utf8').digest('hex');
  }
}
