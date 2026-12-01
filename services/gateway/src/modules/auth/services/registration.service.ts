import type {
  Citizen,
  CreateCitizenInput,
} from '../entities/citizen.entity.js';

import type { CitizenRepository } from '../repositories/citizen.repository.js';
import { DuplicateEmailError } from '../repositories/citizen.repository.js';
import type { PasswordHasher } from '../utils/password-hasher.js';
import { AppError } from '../../../shared/errors/app-error.js';

export interface RegisterCitizenInput {
  full_name: string;
  email: string;
  password: string;
}

export interface RegisteredCitizen {
  id: string;
  full_name: string;
  email: string;
  created_at: Date;
}

export class RegistrationService {
  constructor(
    private readonly citizenRepository: CitizenRepository,
    private readonly passwordHasher: PasswordHasher,
  ) {}

  async register(
    input: RegisterCitizenInput,
  ): Promise<RegisteredCitizen> {
    const normalizedEmail = input.email.trim().toLowerCase();

    const existingCitizen =
      await this.citizenRepository.findByEmail(normalizedEmail);

    if (existingCitizen) {
      throw this.duplicateEmailError();
    }

    const passwordHash = await this.passwordHasher.hash(input.password);

    const citizenInput: CreateCitizenInput = {
      full_name: input.full_name.trim(),
      email: normalizedEmail,
      password_hash: passwordHash,
    };

    let citizen: Citizen;

    try {
      citizen = await this.citizenRepository.create(citizenInput);
    } catch (error) {
      if (error instanceof DuplicateEmailError) {
        throw this.duplicateEmailError();
      }

      throw error;
    }

    return {
      id: citizen.id,
      full_name: citizen.full_name,
      email: citizen.email,
      created_at: citizen.created_at,
    };
  }

  private duplicateEmailError(): AppError {
    return new AppError(
      409,
      'EMAIL_ALREADY_EXISTS',
      'An account with this email already exists.',
    );
  }
}
