/**
 * HTTP helpers. They call the gateway exactly as a browser or mobile app
 * would; the suite never imports gateway source code.
 */
import {
  AUTH_PREFIX,
  GATEWAY_URL,
  REGISTER_PATH,
  RESET_CONFIRM_PATH,
  RESET_REQUEST_PATH,
} from './config';

export interface ApiResponse<T = any> {
  status: number;
  /** Parsed JSON, the raw text if the body is not JSON, or null if empty. */
  body: T;
  /** The body exactly as received, to check "no body" on 204. */
  rawBody: string;
  headers: Headers;
}

/** Sends one request. `body` is JSON-encoded unless `rawBody` is given. */
export async function send<T = any>(
  method: string,
  path: string,
  options: { body?: unknown; rawBody?: string; headers?: Record<string, string> } = {},
): Promise<ApiResponse<T>> {
  const hasJson = options.body !== undefined;
  const response = await fetch(GATEWAY_URL + path, {
    method,
    headers: {
      ...(hasJson ? { 'content-type': 'application/json' } : {}),
      ...options.headers,
    },
    body: options.rawBody ?? (hasJson ? JSON.stringify(options.body) : undefined),
  });

  const rawBody = await response.text();
  let body: any = null;
  if (rawBody) {
    try {
      body = JSON.parse(rawBody);
    } catch {
      body = rawBody;
    }
  }
  return { status: response.status, body, rawBody, headers: response.headers };
}

export const requestReset = (email: unknown) => send('POST', RESET_REQUEST_PATH, { body: { email } });

export const confirmReset = (token: unknown, newPassword: unknown) =>
  send('POST', RESET_CONFIRM_PATH, { body: { token, newPassword } });

export const register = (full_name: string, email: string, password: string) =>
  send('POST', REGISTER_PATH, { body: { full_name, email, password } });

export const login = (email: string, password: string) =>
  send('POST', `${AUTH_PREFIX}/login`, { body: { email, password } });

export const refresh = (refresh_token: string) =>
  send('POST', `${AUTH_PREFIX}/refresh`, { body: { refresh_token } });
