import { buildApp } from './app.js';
import { config } from './config/env.js';
import { databasePool } from './config/database.js';
import { getKeyMaterial } from './config/keys.js';
import { PostgresCitizenRepository } from './modules/auth/repositories/postgres-citizen.repository.js';
import { RegistrationService } from './modules/auth/services/registration.service.js';
import { Argon2PasswordHasher } from './modules/auth/utils/password-hasher.js';
import { PostgresRefreshTokenStore } from './repositories/token.repository.js';
import {
  AuthService,
  type UserIdentity,
  type UserLookup,
} from './services/auth.service.js';
import type { Pool } from 'pg';

class PostgresUserLookup implements UserLookup {
  constructor(private readonly pool: Pool) {}

  async findByEmail(email: string): Promise<UserIdentity | null> {
    const result = await this.pool.query(
      `SELECT id, email, password_hash, role, tenant_id
       FROM auth.users
       WHERE email = $1
       LIMIT 1`,
      [email],
    );
    if (result.rowCount === 0) return null;
    const row = result.rows[0];
    return {
      id: row.id,
      email: row.email,
      passwordHash: row.password_hash,
      role: row.role,
      tenantId: row.tenant_id,
    };
  }
}

async function start(): Promise<void> {
  await getKeyMaterial();

  const citizenRepository = new PostgresCitizenRepository(databasePool);
  const passwordHasher = new Argon2PasswordHasher();
  const registrationService = new RegistrationService(
    citizenRepository,
    passwordHasher,
  );

  const userLookup = new PostgresUserLookup(databasePool);
  const tokenStore = new PostgresRefreshTokenStore(databasePool);
  const authService = new AuthService(userLookup, tokenStore);

  const app = await buildApp({ authService, registrationService });

  let isShuttingDown = false;

  async function shutdown(signal: NodeJS.Signals): Promise<void> {
    if (isShuttingDown) return;

    isShuttingDown = true;
    app.log.info(`Received ${signal}. Shutting down gracefully...`);

    try {
      await app.close();
      await databasePool.end();
      app.log.info('Gateway shut down successfully.');
    } catch (error) {
      app.log.error(error, 'Error during gateway shutdown.');
      process.exitCode = 1;
    }
  }

  process.once('SIGINT', () => void shutdown('SIGINT'));
  process.once('SIGTERM', () => void shutdown('SIGTERM'));

  try {
    await app.listen({
      host: config.HOST,
      port: config.PORT,
    });
  } catch (error) {
    app.log.error(error, 'Failed to start gateway.');
    await app.close();
    await databasePool.end();
    process.exitCode = 1;
  }
}

void start().catch((error: unknown) => {
  console.error('Gateway initialization failed:', error);
  process.exitCode = 1;
});
