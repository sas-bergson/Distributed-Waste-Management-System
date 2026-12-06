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

export type ConsumeRefreshResult =
  | { status: 'CONSUMED'; token: StoredRefreshToken }
  | { status: 'REUSED_OR_REVOKED'; token: StoredRefreshToken }
  | { status: 'EXPIRED'; token: StoredRefreshToken }
  | { status: 'NOT_FOUND' };

export interface RefreshTokenStore {
  create(record: Omit<StoredRefreshToken, 'id'>): Promise<StoredRefreshToken>;
  findByHash(tokenHash: string): Promise<StoredRefreshToken | null>;
  consumeByHash(tokenHash: string): Promise<ConsumeRefreshResult>;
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

  async consumeByHash(tokenHash: string): Promise<ConsumeRefreshResult> {
    const existing = this.records.get(tokenHash);
    if (!existing) return { status: 'NOT_FOUND' };
    if (existing.isUsed || existing.isRevoked) {
      return { status: 'REUSED_OR_REVOKED', token: existing };
    }
    if (existing.expiresAt.getTime() <= Date.now()) {
      return { status: 'EXPIRED', token: existing };
    }
    existing.isUsed = true;
    return { status: 'CONSUMED', token: existing };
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

  private mapRow(row: Record<string, unknown>): StoredRefreshToken {
    return {
      id: String(row.id),
      userId: String(row.user_id),
      role: String(row.role),
      tenantId: String(row.tenant_id),
      tokenHash: String(row.token_hash),
      familyId: String(row.family_id),
      isUsed: Boolean(row.is_used),
      isRevoked: Boolean(row.is_revoked),
      expiresAt: new Date(String(row.expires_at)),
    };
  }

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
    return this.mapRow(result.rows[0]);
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
    return this.mapRow(result.rows[0]);
  }

  async consumeByHash(tokenHash: string): Promise<ConsumeRefreshResult> {
    const claimed = await this.pool.query(
      `UPDATE auth.refresh_tokens
       SET is_used = TRUE
       WHERE token_hash = $1
         AND is_used = FALSE
         AND is_revoked = FALSE
         AND expires_at > NOW()
       RETURNING id, user_id, role, tenant_id, token_hash, family_id, is_used, is_revoked, expires_at`,
      [tokenHash],
    );
    if ((claimed.rowCount ?? 0) > 0) {
      return { status: 'CONSUMED', token: this.mapRow(claimed.rows[0]) };
    }

    const existing = await this.findByHash(tokenHash);
    if (!existing) return { status: 'NOT_FOUND' };
    if (existing.isUsed || existing.isRevoked) {
      return { status: 'REUSED_OR_REVOKED', token: existing };
    }
    return { status: 'EXPIRED', token: existing };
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
