import type { Pool, QueryResultRow } from 'pg';

import type {
  Citizen,
  CreateCitizenInput,
} from '../entities/citizen.entity.js';

import {
  DuplicateEmailError,
  type CitizenRepository,
} from './citizen.repository.js';

interface CitizenRow extends QueryResultRow {
  id: string;
  full_name: string;
  email: string;
  password_hash: string;
  created_at: Date;
}

export class PostgresCitizenRepository implements CitizenRepository {
  constructor(private readonly pool: Pool) {}

  async findByEmail(email: string): Promise<Citizen | null> {
    const result = await this.pool.query<CitizenRow>(
      `SELECT id, full_name, email, password_hash, created_at
       FROM citizens
       WHERE lower(email) = lower($1)
       LIMIT 1`,
      [email],
    );

    return result.rows[0] ?? null;
  }

  async create(input: CreateCitizenInput): Promise<Citizen> {
    try {
      const result = await this.pool.query<CitizenRow>(
        `INSERT INTO citizens (full_name, email, password_hash)
         VALUES ($1, $2, $3)
         RETURNING id, full_name, email, password_hash, created_at`,
        [input.full_name, input.email, input.password_hash],
      );

      return result.rows[0];
    } catch (error) {
      const databaseError = error as {
        code?: string;
        constraint?: string;
      };

      if (
        databaseError.code === '23505' &&
        databaseError.constraint === 'citizens_email_lower_unique'
      ) {
        throw new DuplicateEmailError();
      }

      throw error;
    }
  }

  async updatePasswordHash(
    citizenId: string,
    passwordHash: string,
  ): Promise<void> {
    await this.pool.query(
      `UPDATE citizens
       SET password_hash = $1
       WHERE id = $2`,
      [passwordHash, citizenId],
    );
  }
}
