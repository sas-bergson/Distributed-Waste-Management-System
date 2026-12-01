import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import type { FastifyInstance } from 'fastify';

import { buildApp } from '../../src/app.js';
import type { Citizen } from '../../src/modules/auth/entities/citizen.entity.js';
import type { PasswordResetToken } from '../../src/modules/auth/entities/password-reset-token.entity.js';
import type { CitizenRepository } from '../../src/modules/auth/repositories/citizen.repository.js';
import type { PasswordResetTokenRepository } from '../../src/modules/auth/repositories/password-reset-token.repository.js';
import { PasswordResetService } from '../../src/modules/auth/services/password-reset.service.js';
import { RegistrationService } from '../../src/modules/auth/services/registration.service.js';
import type { PasswordHasher } from '../../src/modules/auth/utils/password-hasher.js';

describe('Password reset routes', () => {
  let app: FastifyInstance;
  let lastDispatchedToken = '';

  const citizens: Citizen[] = [
    {
      id: '00000000-0000-4000-8000-000000000099',
      full_name: 'Alice Citizen',
      email: 'alice@dwms.example.org',
      password_hash: 'hash:initial',
      created_at: new Date('2026-01-01T00:00:00.000Z'),
    },
  ];
  const tokens: PasswordResetToken[] = [];

  const citizenRepository: CitizenRepository = {
    async findByEmail(email) {
      return (
        citizens.find((c) => c.email.toLowerCase() === email.toLowerCase()) ??
        null
      );
    },
    async create(input) {
      const created: Citizen = {
        id: '00000000-0000-4000-8000-000000000100',
        full_name: input.full_name,
        email: input.email,
        password_hash: input.password_hash,
        created_at: new Date(),
      };
      citizens.push(created);
      return created;
    },
    async updatePasswordHash(citizenId, passwordHash) {
      const target = citizens.find((c) => c.id === citizenId);
      if (target) target.password_hash = passwordHash;
    },
  };

  const tokenRepository: PasswordResetTokenRepository = {
    async create(input) {
      const record: PasswordResetToken = {
        id: `tok-${tokens.length + 1}`,
        citizen_id: input.citizen_id,
        token_hash: input.token_hash,
        expires_at: input.expires_at,
        used_at: null,
        created_at: new Date(),
      };
      tokens.push(record);
      return record;
    },
    async findValidByTokenHash(tokenHash, now) {
      return (
        tokens.find(
          (t) =>
            t.token_hash === tokenHash &&
            t.used_at === null &&
            t.expires_at.getTime() > now.getTime(),
        ) ?? null
      );
    },
    async markAsUsed(id, usedAt) {
      const target = tokens.find((t) => t.id === id && t.used_at === null);
      if (!target) return false;
      target.used_at = usedAt;
      return true;
    },
    async invalidateActiveForCitizen(citizenId, invalidatedAt) {
      for (const token of tokens) {
        if (token.citizen_id === citizenId && token.used_at === null) {
          token.used_at = invalidatedAt;
        }
      }
    },
  };

  const passwordHasher: PasswordHasher = {
    async hash(password) {
      return `hash:${password}`;
    },
    async verify(hash, password) {
      return hash === `hash:${password}`;
    },
  };

  beforeAll(async () => {
    const registrationService = new RegistrationService(
      citizenRepository,
      passwordHasher,
    );
    const passwordResetService = new PasswordResetService(
      citizenRepository,
      tokenRepository,
      passwordHasher,
      {
        dispatcher: {
          async dispatchResetToken(_email, rawToken) {
            lastDispatchedToken = rawToken;
          },
        },
      },
    );

    app = await buildApp(registrationService, passwordResetService);
  });

  afterAll(async () => {
    await app.close();
  });

  it('completes full password reset request and confirmation flow (200 -> 204 -> 401 on replay)', async () => {
    const requestRes = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/password-reset/request',
      payload: { email: 'alice@dwms.example.org' },
    });

    expect(requestRes.statusCode).toBe(200);
    expect(lastDispatchedToken).toHaveLength(64);

    const confirmRes = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/password-reset/confirm',
      payload: {
        token: lastDispatchedToken,
        newPassword: 'BrandNewPassword!2026',
      },
    });

    expect(confirmRes.statusCode).toBe(204);
    expect(confirmRes.body).toBe('');
    expect(citizens[0].password_hash).toBe('hash:BrandNewPassword!2026');

    const replayRes = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/password-reset/confirm',
      payload: {
        token: lastDispatchedToken,
        newPassword: 'SecondAttemptPassword!2026',
      },
    });

    expect(replayRes.statusCode).toBe(401);
    expect(replayRes.json()).toEqual({
      error: {
        code: 'INVALID_RESET_TOKEN',
        message:
          'The password reset token is invalid, expired, or has already been used.',
      },
    });
  });

  it('returns 400 on invalid email or short password', async () => {
    const badEmailRes = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/password-reset/request',
      payload: { email: 'not-valid' },
    });
    expect(badEmailRes.statusCode).toBe(400);

    const shortPasswordRes = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/password-reset/confirm',
      payload: {
        token: 'a'.repeat(64),
        newPassword: '123',
      },
    });
    expect(shortPasswordRes.statusCode).toBe(400);
  });
});
