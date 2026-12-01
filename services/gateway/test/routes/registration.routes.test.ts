import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import type { FastifyInstance } from 'fastify';

import { buildApp } from '../../src/app.js';
import type { CitizenRepository } from '../../src/modules/auth/repositories/citizen.repository.js';
import type { PasswordHasher } from '../../src/modules/auth/utils/password-hasher.js';
import { RegistrationService } from '../../src/modules/auth/services/registration.service.js';

const citizenRepository: CitizenRepository = {
  async findByEmail() {
    return null;
  },

  async create(input) {
    return {
      id: '00000000-0000-4000-8000-000000000001',
      full_name: input.full_name,
      email: input.email,
      password_hash: input.password_hash,
      created_at: new Date('2026-01-01T00:00:00.000Z'),
    };
  },
};

const passwordHasher: PasswordHasher = {
  async hash() {
    return 'test-password-hash';
  },

  async verify() {
    return true;
  },
};

const registrationService = new RegistrationService(
  citizenRepository,
  passwordHasher,
);

describe('Gateway application', () => {
  let app: FastifyInstance;

  beforeAll(async () => {
    app = await buildApp(registrationService);
  });

  afterAll(async () => {
    await app.close();
  });

  it('returns a healthy status', async () => {
    const response = await app.inject({
      method: 'GET',
      url: '/health',
    });

    expect(response.statusCode).toBe(200);
    expect(response.json()).toEqual({ status: 'ok' });
  });

  it('registers a citizen with valid input', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/register',
      payload: {
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'StrongPassword123',
      },
    });

    expect(response.statusCode).toBe(201);
    expect(response.json()).toEqual({
      message: 'Citizen registered successfully',
      citizen: {
        id: '00000000-0000-4000-8000-000000000001',
        full_name: 'John Doe',
        email: 'john@example.com',
      },
    });
  });

  it('rejects a request with a missing full name', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/register',
      payload: {
        email: 'john@example.com',
        password: 'StrongPassword123',
      },
    });

    expect(response.statusCode).toBe(400);
  });

  it('rejects an invalid email address', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/register',
      payload: {
        full_name: 'John Doe',
        email: 'not-an-email',
        password: 'StrongPassword123',
      },
    });

    expect(response.statusCode).toBe(400);
  });

  it('rejects a password shorter than eight characters', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/register',
      payload: {
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'short',
      },
    });

    expect(response.statusCode).toBe(400);
  });

  it('rejects unexpected request properties', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/register',
      payload: {
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'StrongPassword123',
        is_admin: true,
      },
    });

    expect(response.statusCode).toBe(400);
  });
});
