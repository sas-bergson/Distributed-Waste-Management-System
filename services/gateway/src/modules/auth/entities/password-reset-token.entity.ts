export interface PasswordResetToken {
  id: string;
  citizen_id: string;
  token_hash: string;
  expires_at: Date;
  used_at: Date | null;
  created_at: Date;
}

export interface CreatePasswordResetTokenInput {
  citizen_id: string;
  token_hash: string;
  expires_at: Date;
}
