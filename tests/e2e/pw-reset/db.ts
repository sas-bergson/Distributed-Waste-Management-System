/**
 * Database fixtures. Used only where HTTP alone cannot reach: the raw
 * reset token is delivered out of band (email) and never returned by the
 * API, so the suite stores tokens it knows and reads back what the gateway
 * stored. Every query is parameterised; table names come from config.
 */
import pg from 'pg';

import { DATABASE_URL, DB } from './config';
import { sha256Hex } from './tokens';

const pool = new pg.Pool({ connectionString: DATABASE_URL, max: 4 });

export async function closeDb(): Promise<void> {
  await pool.end();
}

/** Fails fast with a readable message when the database is not reachable. */
export async function assertDbReachable(): Promise<void> {
  try {
    await pool.query('SELECT 1');
  } catch (error) {
    throw new Error(
      `Cannot reach the gateway database at ${DATABASE_URL.replace(/:[^:@/]+@/, ':***@')}. ` +
        'Set PW_RESET_DATABASE_URL (see README.md). Cause: ' +
        (error as Error).message,
    );
  }
}

export async function citizenIdByEmail(email: string): Promise<string> {
  const { rows } = await pool.query(
    `SELECT id FROM ${DB.citizenTable} WHERE lower(email) = lower($1)`,
    [email],
  );
  if (rows.length !== 1) {
    throw new Error(`Expected exactly one citizen with email ${email}, found ${rows.length}.`);
  }
  return rows[0].id as string;
}

export async function passwordHashOf(citizenId: string): Promise<string> {
  const { rows } = await pool.query(`SELECT password_hash FROM ${DB.citizenTable} WHERE id = $1`, [citizenId]);
  return rows[0].password_hash as string;
}

/**
 * Stores a reset token the suite knows, hashed the way the spec says the
 * gateway stores it. `expiresInMinutes` may be negative (already expired).
 */
export async function seedResetToken(
  citizenId: string,
  rawToken: string,
  options: { expiresInMinutes?: number; used?: boolean } = {},
): Promise<void> {
  const expiresInMinutes = options.expiresInMinutes ?? 15;
  await pool.query(
    `INSERT INTO ${DB.tokenTable} (citizen_id, token_hash, expires_at, used_at)
     VALUES ($1, $2, now() + make_interval(secs => $3), CASE WHEN $4 THEN now() ELSE NULL END)`,
    [citizenId, sha256Hex(rawToken), expiresInMinutes * 60, options.used === true],
  );
}

export interface StoredToken {
  token_hash: string;
  expires_at: Date;
  used_at: Date | null;
  created_at: Date;
}

/** Every token row of one citizen, newest first. */
export async function tokensOf(citizenId: string): Promise<StoredToken[]> {
  const { rows } = await pool.query(
    `SELECT token_hash, expires_at, used_at, created_at
       FROM ${DB.tokenTable}
      WHERE citizen_id = $1
      ORDER BY created_at DESC`,
    [citizenId],
  );
  return rows as StoredToken[];
}

/** Database clock, so TTL checks do not depend on the test machine's clock. */
export async function dbNow(): Promise<Date> {
  const { rows } = await pool.query('SELECT now() AS now');
  return rows[0].now as Date;
}
