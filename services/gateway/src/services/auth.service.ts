import crypto from 'node:crypto';
import bcrypt from 'bcryptjs';
import { env } from '../config/env.js';
import type { RefreshTokenStore } from '../repositories/token.repository.js';
import { TokenService } from './token.service.js';

export interface UserIdentity {
  id: string;
  email: string;
  passwordHash: string;
  role: string;
  tenantId: string;
}

export interface UserLookup {
  findByEmail(email: string): Promise<UserIdentity | null>;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: 'Bearer';
  expires_in: number;
}

export class AuthError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    public readonly statusCode = 401,
  ) {
    super(message);
  }
}

export class AuthService {
  constructor(
    private readonly users: UserLookup,
    private readonly tokens: RefreshTokenStore,
    private readonly tokenService: TokenService = new TokenService(),
  ) {}

  async login(email: string, password: string): Promise<TokenPair> {
    const user = await this.users.findByEmail(email.toLowerCase().trim());
    if (!user) {
      throw new AuthError('INVALID_CREDENTIALS', 'Invalid email or password', 401);
    }

    const passwordValid = await bcrypt.compare(password, user.passwordHash);
    if (!passwordValid) {
      throw new AuthError('INVALID_CREDENTIALS', 'Invalid email or password', 401);
    }

    const familyId = crypto.randomUUID();
    return this.issueTokenPair({
      userId: user.id,
      role: user.role,
      tenantId: user.tenantId,
      familyId,
    });
  }

  async refresh(rawRefreshToken: string): Promise<TokenPair> {
    const tokenHash = this.tokenService.hashRefreshToken(rawRefreshToken);
    const existing = await this.tokens.findByHash(tokenHash);

    if (!existing) {
      throw new AuthError('INVALID_REFRESH_TOKEN', 'Refresh token not recognized', 401);
    }

    // Reuse detection: if an already-rotated token is presented again,
    // revoke the entire token family immediately to neutralize token theft.
    if (existing.isUsed || existing.isRevoked) {
      await this.tokens.revokeFamily(existing.familyId);
      throw new AuthError(
        'TOKEN_REUSE_DETECTED',
        'Refresh token reuse detected; session family revoked',
        401,
      );
    }

    if (existing.expiresAt.getTime() <= Date.now()) {
      await this.tokens.revokeFamily(existing.familyId);
      throw new AuthError('REFRESH_TOKEN_EXPIRED', 'Refresh token has expired', 401);
    }

    await this.tokens.markAsUsed(existing.id);

    return this.issueTokenPair({
      userId: existing.userId,
      role: existing.role,
      tenantId: existing.tenantId,
      familyId: existing.familyId,
    });
  }

  async logout(rawRefreshToken: string): Promise<void> {
    const tokenHash = this.tokenService.hashRefreshToken(rawRefreshToken);
    const existing = await this.tokens.findByHash(tokenHash);

    if (!existing) {
      throw new AuthError('INVALID_REFRESH_TOKEN', 'Refresh token not recognized', 401);
    }

    await this.tokens.revokeFamily(existing.familyId);
  }

  private async issueTokenPair(params: {
    userId: string;
    role: string;
    tenantId: string;
    familyId: string;
  }): Promise<TokenPair> {
    const { token: accessToken, expiresIn } = await this.tokenService.signAccessToken({
      userId: params.userId,
      role: params.role,
      tenantId: params.tenantId,
    });

    const { rawToken, tokenHash } = this.tokenService.generateRefreshToken();
    const expiresAt = new Date(
      Date.now() + env.JWT_REFRESH_TOKEN_TTL_DAYS * 24 * 60 * 60 * 1000,
    );

    await this.tokens.create({
      userId: params.userId,
      role: params.role,
      tenantId: params.tenantId,
      tokenHash,
      familyId: params.familyId,
      isUsed: false,
      isRevoked: false,
      expiresAt,
    });

    return {
      access_token: accessToken,
      refresh_token: rawToken,
      token_type: 'Bearer',
      expires_in: expiresIn,
    };
  }
}
