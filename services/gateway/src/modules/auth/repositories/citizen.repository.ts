import type {
  Citizen,
  CreateCitizenInput,
} from '../entities/citizen.entity.js';

export class DuplicateEmailError extends Error {
  constructor() {
    super('A citizen with this email already exists.');
    this.name = 'DuplicateEmailError';
  }
}

export interface CitizenRepository {
  findByEmail(email: string): Promise<Citizen | null>;
  create(input: CreateCitizenInput): Promise<Citizen>;
  updatePasswordHash?(citizenId: string, passwordHash: string): Promise<void>;
}
