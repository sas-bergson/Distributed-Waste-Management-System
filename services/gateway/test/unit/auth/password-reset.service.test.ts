import { describe, expect, it } from 'vitest';

import type { Citizen } from '../../../src/modules/auth/entities/citizen.entity.js';
import type {
  CreatePasswordResetTokenInput,
  PasswordResetToken,
} from '../../../src/modules/auth/entities/password-reset-token.entity.js';
import type { CitizenRepository } from '../../../src/modules/auth/repositories/citizen.repository.js';
import type { PasswordResetTokenRepository } from '../../../src/modules/auth/repositories/password-reset-token.repository.js';
import {
  hashResetToken,
  PasswordResetService,
} from '../../../src/modules/auth/services/password-reset.service.js';
import type { PasswordHasher } from '../../../src/modules/auth/utils/password-hasher.js';
import { AppError } from '../../../src/shared/errors/app-error.js';

function createInMemoryHarness(initialCitizens: Citizen[] = []) {
  const citizens = new Map<string, Citizen>(
    initialCitizens.map((c) => [c.id, { ...c }]),
  );
  const tokens: PasswordResetToken[] = [];
  const dispatched: Array<{ email: string; rawToken: string; expiresAt: Date }> = [];
  let currentTime = new Date('2026-11-30T20:00:00.000Z');

  const citizenRepository: CitizenRepository = {
    async findByEmail(email) {
      for (const citizen of citizens.values()) {
        if (citizen.email.toLowerCase() === email.toLowerCase()) {
          return { ...citizen };
        }
      }
      return null;
    },
    async create(input) {
      const citizen: Citizen = {
        id: `citizen-${citizens.size + 1}`,
        full_name: input.full_name,
        email: input.email,
        password_hash: input.password_hash,
        created_at: currentTime,
      };
      citizens.set(citizen.id, citizen);
      return { ...citizen };
    },
    async updatePasswordHash(citizenId, passwordHash) {
      const existing = citizens.get(citizenId);
      if (existing) {
        existing.password_hash = passwordHash;
      }
    },
  };

  const tokenRepository: PasswordResetTokenRepository = {
    async create(input: CreatePasswordResetTokenInput) {
      const record: PasswordResetToken = {
        id: `token-${tokens.length + 1}`,
        citizen_id: input.citizen_id,
        token_hash: input.token_hash,
        expires_at: input.expires_at,
        used_at: null,
        created_at: currentTime,
      };
      tokens.push(record);
      return { ...record };
    },
    async findValidByTokenHash(tokenHash, now) {
      const found = tokens.find(
        (t) =>
          t.token_hash === tokenHash &&
          t.used_at === null &&
          t.expires_at.getTime() > now.getTime(),
      );
      return found ? { ...found } : null;
    },
    async markAsUsed(id, usedAt) {
      const found = tokens.find((t) => t.id === id && t.used_at === null);
      if (!found) return false;
      found.used_at = usedAt;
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
      return `argon2id:${password}`;
    },
    async verify(hash, password) {
      return hash === `argon2id:${password}`;
    },
  };

  const service = new PasswordResetService(
    citizenRepository,
    tokenRepository,
    passwordHasher,
    {
      ttlMinutes: 15,
      now: () => currentTime,
      dispatcher: {
        async dispatchResetToken(email, rawToken, expiresAt) {
          dispatched.push({ email, rawToken, expiresAt });
        },
      },
    },
  );

  return {
    service,
    citizens,
    tokens,
    dispatched,
    advanceMinutes(minutes: number) {
      currentTime = new Date(currentTime.getTime() + minutes * 60 * 1000);
    },
  };
}

describe('PasswordResetService', () => {
  const existingCitizen: Citizen = {
    id: '00000000-0000-4000-8000-000000000010',
    full_name: 'Rostant Wandja',
    email: 'rostant@dwms.example.org',
    password_hash: 'argon2id:OldPassword123',
    created_at: new Date('2026-01-01T00:00:00.000Z'),
  };

  it('stores only SHA-256 hash and dispatches raw token for existing citizen', async () => {
    const harness = createInMemoryHarness([existingCitizen]);

    const response = await harness.service.requestReset('  ROSTANT@DWMS.EXAMPLE.ORG ');

    expect(response.message).toContain('If an account with that email exists');
    expect(harness.dispatched).toHaveLength(1);
    expect(harness.tokens).toHaveLength(1);

    const rawToken = harness.dispatched[0].rawToken;
    expect(harness.tokens[0].token_hash).toBe(hashResetToken(rawToken));
    expect(harness.tokens[0].token_hash).not.toBe(rawToken);
  });

  it('returns identical anti-enumeration response when email does not exist', async () => {
    const harness = createInMemoryHarness([existingCitizen]);

    const response = await harness.service.requestReset('unknown@dwms.example.org');

    expect(response.message).toContain('If an account with that email exists');
    expect(harness.dispatched).toHaveLength(0);
    expect(harness.tokens).toHaveLength(0);
  });

  it('invalidates prior unused tokens when a new reset is requested', async () => {
    const harness = createInMemoryHarness([existingCitizen]);

    await harness.service.requestReset(existingCitizen.email);
    const firstToken = harness.dispatched[0].rawToken;

    harness.advanceMinutes(2);
    await harness.service.requestReset(existingCitizen.email);
    const secondToken = harness.dispatched[1].rawToken;

    expect(harness.tokens[0].used_at).not.toBeNull();
    expect(harness.tokens[1].used_at).toBeNull();

    await expect(
      harness.service.confirmReset(firstToken, 'NewValidPassword123'),
    ).rejects.toMatchObject({ statusCode: 401, code: 'INVALID_RESET_TOKEN' });

    await harness.service.confirmReset(secondToken, 'NewValidPassword123');
    expect(harness.citizens.get(existingCitizen.id)?.password_hash).toBe(
      'argon2id:NewValidPassword123',
    );
  });

  it('updates password hash once and rejects token reuse (single-use)', async () => {
    const harness = createInMemoryHarness([existingCitizen]);

    await harness.service.requestReset(existingCitizen.email);
    const rawToken = harness.dispatched[0].rawToken;

    await harness.service.confirmReset(rawToken, 'UpdatedPass!2026');
    expect(harness.citizens.get(existingCitizen.id)?.password_hash).toBe(
      'argon2id:UpdatedPass!2026',
    );

    await expect(
      harness.service.confirmReset(rawToken, 'AnotherPass!2026'),
    ).rejects.toBeInstanceOf(AppError);
  });

  it('rejects expired tokens after 15-minute TTL', async () => {
    const harness = createInMemoryHarness([existingCitizen]);

    await harness.service.requestReset(existingCitizen.email);
    const rawToken = harness.dispatched[0].rawToken;

    harness.advanceMinutes(16);

    await expect(
      harness.service.confirmReset(rawToken, 'LatePassword!2026'),
    ).rejects.toMatchObject({ statusCode: 401, code: 'INVALID_RESET_TOKEN' });
  });
});
