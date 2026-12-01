import type { Pool } from 'pg';

export interface StoredRefreshToken {
  id: string;
  userId: string;
  role: string;
  tenantId: string;
  tokenHash: string;
  familyId: string;
  isUsed: boolean;
  isRevoked: boolean;
  expiresAt: Date;
}

export interface RefreshTokenStore {
  create(record: Omit<StoredRefreshToken, 'id'>): Promise<StoredRefreshToken>;
  findByHash(tokenHash: string): Promise<StoredRefreshToken | null>;
  markAsUsed(id: string): Promise<void>;
  revokeFamily(familyId: string): Promise<void>;
}

export class InMemoryRefreshTokenStore implements RefreshTokenStore {
  private records = new Map<string, StoredRefreshToken>();
  private counter = 0;

  async create(record: Omit<StoredRefreshToken, 'id'>): Promise<StoredRefreshToken> {
    const id = `rt_${++this.counter}`;
    const stored: StoredRefreshToken = { ...record, id };
    this.records.set(record.tokenHash, stored);
    return stored;
  }

  async findByHash(tokenHash: string): Promise<StoredRefreshToken | null> {
    return this.records.get(tokenHash) ?? null;
  }

  async markAsUsed(id: string): Promise<void> {
    for (const item of this.records.values()) {
      if (item.id === id) {
        item.isUsed = true;
        return;
      }
    }
  }

  async revokeFamily(familyId: string): Promise<void> {
    for (const item of this.records.values()) {
      if (item.familyId === familyId) {
        item.isRevoked = true;
      }
    }
  }
}

export class PostgresRefreshTokenStore implements RefreshTokenStore {
  constructor(private readonly pool: Pool) {}

  async create(record: Omit<StoredRefreshToken, 'id'>): Promise<StoredRefreshToken> {
    const result = await this.pool.query(
      `INSERT INTO auth.refresh_tokens
        (user_id, role, tenant_id, token_hash, family_id, is_used, is_revoked, expires_at)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
       RETURNING id, user_id, role, tenant_id, token_hash, family_id, is_used, is_revoked, expires_at`,
      [
        record.userId,
        record.role,
        record.tenantId,
        record.tokenHash,
        record.familyId,
        record.isUsed,
        record.isRevoked,
        record.expiresAt,
      ],
    );
    const row = result.rows[0];
    return {
      id: row.id,
      userId: row.user_id,
      role: row.role,
      tenantId: row.tenant_id,
      tokenHash: row.token_hash,
      familyId: row.family_id,
      isUsed: row.is_used,
      isRevoked: row.is_revoked,
      expiresAt: new Date(row.expires_at),
    };
  }

  async findByHash(tokenHash: string): Promise<StoredRefreshToken | null> {
    const result = await this.pool.query(
      `SELECT id, user_id, role, tenant_id, token_hash, family_id, is_used, is_revoked, expires_at
       FROM auth.refresh_tokens
       WHERE token_hash = $1
       LIMIT 1`,
      [tokenHash],
    );
    if (result.rowCount === 0) return null;
    const row = result.rows[0];
    return {
      id: row.id,
      userId: row.user_id,
      role: row.role,
      tenantId: row.tenant_id,
      tokenHash: row.token_hash,
      familyId: row.family_id,
      isUsed: row.is_used,
      isRevoked: row.is_revoked,
      expiresAt: new Date(row.expires_at),
    };
  }

  async markAsUsed(id: string): Promise<void> {
    await this.pool.query(
      `UPDATE auth.refresh_tokens SET is_used = TRUE WHERE id = $1`,
      [id],
    );
  }

  async revokeFamily(familyId: string): Promise<void> {
    await this.pool.query(
      `UPDATE auth.refresh_tokens SET is_revoked = TRUE WHERE family_id = $1`,
      [familyId],
    );
  }
}
