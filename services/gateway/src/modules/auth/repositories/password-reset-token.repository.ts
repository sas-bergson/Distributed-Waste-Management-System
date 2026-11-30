import type {
  CreatePasswordResetTokenInput,
  PasswordResetToken,
} from '../entities/password-reset-token.entity.js';

export interface PasswordResetTokenRepository {
  create(input: CreatePasswordResetTokenInput): Promise<PasswordResetToken>;
  findValidByTokenHash(
    tokenHash: string,
    now: Date,
  ): Promise<PasswordResetToken | null>;
  markAsUsed(id: string, usedAt: Date): Promise<boolean>;
  invalidateActiveForCitizen(citizenId: string, invalidatedAt: Date): Promise<void>;
}
