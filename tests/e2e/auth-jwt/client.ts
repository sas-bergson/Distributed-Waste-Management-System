import { createRemoteJWKSet, jwtVerify } from 'jose';
import { ADR, AUTH_PREFIX, GATEWAY_URL, TEST_EMAIL, TEST_PASSWORD } from './config';

/** What every helper returns: the HTTP status, the parsed body and the headers. */
export interface ApiResponse<T = any> {
  status: number;
  body: T;
  headers: Headers;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

/** Sends one HTTP request to the gateway, exactly like a real client would. */
export async function request<T = any>(
  method: string,
  path: string,
  body?: unknown,
  headers: Record<string, string> = {},
): Promise<ApiResponse<T>> {
  const response = await fetch(GATEWAY_URL + path, {
    method,
    headers: {
      ...(body !== undefined ? { 'content-type': 'application/json' } : {}),
      ...headers,
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  const text = await response.text();
  let parsed: any = text;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    // Not JSON: keep the raw text so the test can still show it.
  }

  return { status: response.status, body: parsed, headers: response.headers };
}

export const login = (email = TEST_EMAIL, password = TEST_PASSWORD) =>
  request<TokenPair>('POST', `${AUTH_PREFIX}/login`, { email, password });

export const refresh = (refresh_token: string) =>
  request<TokenPair>('POST', `${AUTH_PREFIX}/refresh`, { refresh_token });

export const logout = (refresh_token: string) =>
  request('POST', `${AUTH_PREFIX}/logout`, { refresh_token });

/**
 * Logs in with the test account. If that fails, it stops with a clear
 * message, so you know the problem is the setup and not the test.
 */
export async function loginOrThrow(): Promise<TokenPair> {
  const response = await login();
  if (response.status !== 200) {
    throw new Error(
      `Login with the test account failed (HTTP ${response.status}): ${JSON.stringify(response.body)}. ` +
        'Is the gateway running, and is the test user seeded in the database?',
    );
  }
  return response.body;
}

/** The gateway's public keys, fetched the same way other microservices would. */
export const jwks = createRemoteJWKSet(new URL(`${GATEWAY_URL}/.well-known/jwks.json`));

/** Verifies a token the strict way ADR-0001 requires (RS256 only, right issuer and audience). */
export const verifyLikeAMicroservice = (token: string) =>
  jwtVerify(token, jwks, {
    algorithms: [ADR.algorithm],
    issuer: ADR.issuer,
    audience: ADR.audience,
    clockTolerance: ADR.clockToleranceSeconds,
  });
