import { describe, it, expect, vi, beforeEach } from 'vitest';

import { RegistrationService } from '../../../src/modules/auth/services/registration.service.js';
import {
  DuplicateEmailError,
  type CitizenRepository,
} from '../../../src/modules/auth/repositories/citizen.repository.js';
import type { PasswordHasher } from '../../../src/modules/auth/utils/password-hasher.js';
import type {
  Citizen,
  CreateCitizenInput,
} from '../../../src/modules/auth/entities/citizen.entity.js';

describe('RegistrationService', () => {
  let repository: CitizenRepository;
  let passwordHasher: PasswordHasher;
  let service: RegistrationService;

  const savedCitizen: Citizen = {
    id: 'citizen-123',
    full_name: 'John Doe',
    email: 'john@example.com',
    password_hash: 'argon2-hashed-password',
    created_at: new Date('2026-11-29T10:00:00.000Z'),
  };

  beforeEach(() => {
    repository = {
      findByEmail: vi.fn().mockResolvedValue(null),
      create: vi.fn().mockImplementation(
        async (input: CreateCitizenInput) => ({
          ...savedCitizen,
          ...input,
        }),
      ),
    };

    passwordHasher = {
      hash: vi.fn().mockResolvedValue('argon2-hashed-password'),
      verify: vi.fn(),
    };

    service = new RegistrationService(repository, passwordHasher);
  });

  it('registers a new citizen successfully', async () => {
    const result = await service.register({
      full_name: 'John Doe',
      email: 'john@example.com',
      password: 'A-Strong-Password-123',
    });

    expect(result).toEqual({
      id: 'citizen-123',
      full_name: 'John Doe',
      email: 'john@example.com',
      created_at: savedCitizen.created_at,
    });

    expect(repository.findByEmail).toHaveBeenCalledWith('john@example.com');
    expect(passwordHasher.hash).toHaveBeenCalledWith(
      'A-Strong-Password-123',
    );

    expect(repository.create).toHaveBeenCalledWith({
      full_name: 'John Doe',
      email: 'john@example.com',
      password_hash: 'argon2-hashed-password',
    });

    expect(result).not.toHaveProperty('password_hash');
  });

  it('normalizes the email and full name before saving', async () => {
    await service.register({
      full_name: '  John Doe  ',
      email: '  JOHN@EXAMPLE.COM  ',
      password: 'A-Strong-Password-123',
    });

    expect(repository.findByEmail).toHaveBeenCalledWith(
      'john@example.com',
    );

    expect(repository.create).toHaveBeenCalledWith({
      full_name: 'John Doe',
      email: 'john@example.com',
      password_hash: 'argon2-hashed-password',
    });
  });

  it('rejects registration when the email already exists', async () => {
    vi.mocked(repository.findByEmail).mockResolvedValue(savedCitizen);

    await expect(
      service.register({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'A-Strong-Password-123',
      }),
    ).rejects.toMatchObject({
      statusCode: 409,
      code: 'EMAIL_ALREADY_EXISTS',
    });

    expect(passwordHasher.hash).not.toHaveBeenCalled();
    expect(repository.create).not.toHaveBeenCalled();
  });

  it('rejects a duplicate detected during database insertion', async () => {
    vi.mocked(repository.create).mockRejectedValue(
      new DuplicateEmailError(),
    );

    await expect(
      service.register({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'A-Strong-Password-123',
      }),
    ).rejects.toMatchObject({
      statusCode: 409,
      code: 'EMAIL_ALREADY_EXISTS',
    });

    expect(repository.create).toHaveBeenCalledOnce();
  });

  it('does not create a citizen when password hashing fails', async () => {
    vi.mocked(passwordHasher.hash).mockRejectedValue(
      new Error('Password hashing failed'),
    );

    await expect(
      service.register({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'A-Strong-Password-123',
      }),
    ).rejects.toThrow('Password hashing failed');

    expect(repository.create).not.toHaveBeenCalled();
  });
});
