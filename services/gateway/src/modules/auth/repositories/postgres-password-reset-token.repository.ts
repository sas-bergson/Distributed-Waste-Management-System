import type { Pool, QueryResultRow } from 'pg';

import type {
  CreatePasswordResetTokenInput,
  PasswordResetToken,
} from '../entities/password-reset-token.entity.js';
import type { PasswordResetTokenRepository } from './password-reset-token.repository.js';

interface PasswordResetTokenRow extends QueryResultRow {
  id: string;
  citizen_id: string;
  token_hash: string;
  expires_at: Date;
  used_at: Date | null;
  created_at: Date;
}

export class PostgresPasswordResetTokenRepository
  implements PasswordResetTokenRepository
{
  constructor(private readonly pool: Pool) {}

  async create(
    input: CreatePasswordResetTokenInput,
  ): Promise<PasswordResetToken> {
    const result = await this.pool.query<PasswordResetTokenRow>(
      `INSERT INTO password_reset_tokens (citizen_id, token_hash, expires_at)
       VALUES ($1, $2, $3)
       RETURNING id, citizen_id, token_hash, expires_at, used_at, created_at`,
      [input.citizen_id, input.token_hash, input.expires_at],
    );

    return result.rows[0];
  }

  async findValidByTokenHash(
    tokenHash: string,
    now: Date,
  ): Promise<PasswordResetToken | null> {
    const result = await this.pool.query<PasswordResetTokenRow>(
      `SELECT id, citizen_id, token_hash, expires_at, used_at, created_at
       FROM password_reset_tokens
       WHERE token_hash = $1
         AND used_at IS NULL
         AND expires_at > $2
       LIMIT 1`,
      [tokenHash, now],
    );

    return result.rows[0] ?? null;
  }

  async markAsUsed(id: string, usedAt: Date): Promise<boolean> {
    const result = await this.pool.query(
      `UPDATE password_reset_tokens
       SET used_at = $1
       WHERE id = $2
         AND used_at IS NULL`,
      [usedAt, id],
    );

    return (result.rowCount ?? 0) > 0;
  }

  async invalidateActiveForCitizen(
    citizenId: string,
    invalidatedAt: Date,
  ): Promise<void> {
    await this.pool.query(
      `UPDATE password_reset_tokens
       SET used_at = $1
       WHERE citizen_id = $2
         AND used_at IS NULL`,
      [invalidatedAt, citizenId],
    );
  }
}
