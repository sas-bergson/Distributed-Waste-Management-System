import { buildApp } from './app.js';
import { config } from './config/env.js';
import { databasePool } from './config/database.js';
import { PostgresCitizenRepository } from './modules/auth/repositories/postgres-citizen.repository.js';
import { PostgresPasswordResetTokenRepository } from './modules/auth/repositories/postgres-password-reset-token.repository.js';
import { RegistrationService } from './modules/auth/services/registration.service.js';
import { PasswordResetService } from './modules/auth/services/password-reset.service.js';
import { Argon2PasswordHasher } from './modules/auth/utils/password-hasher.js';

async function start(): Promise<void> {
  const citizenRepository = new PostgresCitizenRepository(databasePool);
  const passwordResetTokenRepository =
    new PostgresPasswordResetTokenRepository(databasePool);
  const passwordHasher = new Argon2PasswordHasher();

  const registrationService = new RegistrationService(
    citizenRepository,
    passwordHasher,
  );
  const passwordResetService = new PasswordResetService(
    citizenRepository,
    passwordResetTokenRepository,
    passwordHasher,
  );

  const app = await buildApp(registrationService, passwordResetService);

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
