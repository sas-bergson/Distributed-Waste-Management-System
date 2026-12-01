import { createHash, randomBytes } from 'node:crypto';

import { AppError } from '../../../shared/errors/app-error.js';
import type { CitizenRepository } from '../repositories/citizen.repository.js';
import type { PasswordResetTokenRepository } from '../repositories/password-reset-token.repository.js';
import type { PasswordHasher } from '../utils/password-hasher.js';

export interface ResetTokenDispatcher {
  dispatchResetToken(email: string, rawToken: string, expiresAt: Date): Promise<void>;
}

export interface PasswordResetServiceOptions {
  ttlMinutes?: number;
  now?: () => Date;
  dispatcher?: ResetTokenDispatcher;
}

const DEFAULT_TTL_MINUTES = 15;

export function hashResetToken(rawToken: string): string {
  return createHash('sha256').update(rawToken, 'utf8').digest('hex');
}

export class PasswordResetService {
  private readonly ttlMinutes: number;
  private readonly now: () => Date;
  private readonly dispatcher?: ResetTokenDispatcher;

  constructor(
    private readonly citizenRepository: CitizenRepository,
    private readonly tokenRepository: PasswordResetTokenRepository,
    private readonly passwordHasher: PasswordHasher,
    options: PasswordResetServiceOptions = {},
  ) {
    this.ttlMinutes = options.ttlMinutes ?? DEFAULT_TTL_MINUTES;
    this.now = options.now ?? (() => new Date());
    this.dispatcher = options.dispatcher;
  }

  async requestReset(email: string): Promise<{ message: string }> {
    const normalizedEmail = email.trim().toLowerCase();
    const citizen = await this.citizenRepository.findByEmail(normalizedEmail);

    if (citizen) {
      const currentTime = this.now();
      const expiresAt = new Date(
        currentTime.getTime() + this.ttlMinutes * 60 * 1000,
      );
      const rawToken = randomBytes(32).toString('hex');
      const tokenHash = hashResetToken(rawToken);

      await this.tokenRepository.invalidateActiveForCitizen(
        citizen.id,
        currentTime,
      );

      await this.tokenRepository.create({
        citizen_id: citizen.id,
        token_hash: tokenHash,
        expires_at: expiresAt,
      });

      if (this.dispatcher) {
        await this.dispatcher.dispatchResetToken(
          citizen.email,
          rawToken,
          expiresAt,
        );
      }
    }

    return {
      message:
        'If an account with that email exists, password reset instructions have been sent.',
    };
  }

  async confirmReset(rawToken: string, newPassword: string): Promise<void> {
    if (!this.citizenRepository.updatePasswordHash) {
      throw new AppError(
        500,
        'REPOSITORY_MISCONFIGURED',
        'Citizen repository does not support password updates.',
      );
    }

    const currentTime = this.now();
    const tokenHash = hashResetToken(rawToken.trim());
    const storedToken = await this.tokenRepository.findValidByTokenHash(
      tokenHash,
      currentTime,
    );

    if (!storedToken) {
      throw new AppError(
        401,
        'INVALID_RESET_TOKEN',
        'The password reset token is invalid, expired, or has already been used.',
      );
    }

    const consumed = await this.tokenRepository.markAsUsed(
      storedToken.id,
      currentTime,
    );

    if (!consumed) {
      throw new AppError(
        401,
        'INVALID_RESET_TOKEN',
        'The password reset token is invalid, expired, or has already been used.',
      );
    }

    const newPasswordHash = await this.passwordHasher.hash(newPassword);
    await this.citizenRepository.updatePasswordHash(
      storedToken.citizen_id,
      newPasswordHash,
    );
  }
}
