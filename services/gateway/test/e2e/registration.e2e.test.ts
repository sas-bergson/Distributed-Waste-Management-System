import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
} from 'vitest';

import type { FastifyInstance } from 'fastify';
import { buildApp } from '../../src/app.js';

import {
  DuplicateEmailError,
  type CitizenRepository,
} from '../../src/modules/auth/repositories/citizen.repository.js';

import type {
  Citizen,
  CreateCitizenInput,
} from '../../src/modules/auth/entities/citizen.entity.js';

import type {
  PasswordHasher,
} from '../../src/modules/auth/utils/password-hasher.js';

import {
  RegistrationService,
} from '../../src/modules/auth/services/registration.service.js';

// Stateful in-memory repository for registration tests.
class InMemoryCitizenRepository implements CitizenRepository {
  private citizens = new Map<string, Citizen>();
  private nextId = 1;

  async findByEmail(email: string): Promise<Citizen | null> {
    return this.citizens.get(email.trim().toLowerCase()) ?? null;
  }

  async create(input: CreateCitizenInput): Promise<Citizen> {
    const normalizedEmail = input.email.trim().toLowerCase();

    if (this.citizens.has(normalizedEmail)) {
      throw new DuplicateEmailError();
    }

    const citizen: Citizen = {
      id: `00000000-0000-4000-8000-${String(this.nextId++).padStart(12, '0')}`,
      full_name: input.full_name,
      email: normalizedEmail,
      password_hash: input.password_hash,
      created_at: new Date(),
    };

    this.citizens.set(normalizedEmail, citizen);

    return citizen;
  }
}

// Fake password hasher for testing.
const passwordHasher: PasswordHasher = {
  async hash(password: string): Promise<string> {
    return `hashed-${password}`;
  },

  async verify(): Promise<boolean> {
    return true;
  },
};

describe('Citizen registration integration tests', () => {
  let app: FastifyInstance;
  let repository: InMemoryCitizenRepository;

  beforeEach(async () => {
    repository = new InMemoryCitizenRepository();

    const registrationService = new RegistrationService(
      repository,
      passwordHasher,
    );

    app = await buildApp(registrationService);
  });

  afterEach(async () => {
    await app.close();
  });

  it('normalizes the email and full name before registration', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/register',
      payload: {
        full_name: '  John Doe  ',
        email: 'JOHN@EXAMPLE.COM',
        password: 'StrongPassword123',
      },
    });

    expect(response.statusCode).toBe(201);

    const storedCitizen = await repository.findByEmail(
      'john@example.com',
    );

    expect(storedCitizen?.email).toBe('john@example.com');
    expect(storedCitizen?.full_name).toBe('John Doe');
  });

  it('rejects registration when the email already exists', async () => {
    const firstResponse = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/register',
      payload: {
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'StrongPassword123',
      },
    });

    const secondResponse = await app.inject({
      method: 'POST',
      url: '/api/v1/auth/register',
      payload: {
        full_name: 'Jane Doe',
        email: 'JOHN@EXAMPLE.COM',
        password: 'AnotherPassword123',
      },
    });

    expect(firstResponse.statusCode).toBe(201);
    expect(secondResponse.statusCode).toBe(409);
    expect(secondResponse.json().error.code).toBe(
      'EMAIL_ALREADY_EXISTS',
    );
  });

  it('stores a hashed password and never exposes it in the response', async () => {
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

    const storedCitizen = await repository.findByEmail(
      'john@example.com',
    );

    expect(storedCitizen?.password_hash).toBe(
      'hashed-StrongPassword123',
    );

    expect(response.json().citizen).not.toHaveProperty(
      'password_hash',
    );
  });

  it('allows only one successful registration when two requests use the same email simultaneously', async () => {
    const payload = {
      full_name: 'John Doe',
      email: 'john@example.com',
      password: 'StrongPassword123',
    };

    const responses = await Promise.all([
      app.inject({
        method: 'POST',
        url: '/api/v1/auth/register',
        payload,
      }),
      app.inject({
        method: 'POST',
        url: '/api/v1/auth/register',
        payload,
      }),
    ]);

    const statusCodes = responses
      .map((response) => response.statusCode)
      .sort();

    expect(statusCodes).toEqual([201, 409]);
  });
});