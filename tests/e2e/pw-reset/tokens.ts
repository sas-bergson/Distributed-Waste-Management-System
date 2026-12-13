import { createHash, randomBytes } from 'node:crypto';

/**
 * A raw reset token in the format the spec describes: 32 random bytes,
 * hex-encoded (64 characters).
 */
export function newRawToken(): string {
  return randomBytes(32).toString('hex');
}

/** What the gateway must store instead of the raw token: its SHA-256 hex digest. */
export function sha256Hex(value: string): string {
  return createHash('sha256').update(value, 'utf8').digest('hex');
}
