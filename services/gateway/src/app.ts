import Fastify, {
  type FastifyInstance,
  type FastifyError,
} from 'fastify';

import { config } from './config/env.js';
import { AppError } from './shared/errors/app-error.js';
import { registrationRoutes } from './modules/auth/routes/registration.routes.js';
import { passwordResetRoutes } from './modules/auth/routes/password-reset.routes.js';
import type { RegistrationService } from './modules/auth/services/registration.service.js';
import type { PasswordResetService } from './modules/auth/services/password-reset.service.js';

export async function buildApp(
  registrationService: RegistrationService,
  passwordResetService?: PasswordResetService,
): Promise<FastifyInstance> {
  const app = Fastify({
    logger:
      config.NODE_ENV === 'test'
        ? false
        : {
            level: config.NODE_ENV === 'production' ? 'info' : 'debug',
          },
    ajv: {
      customOptions: {
        removeAdditional: false,
      },
    },
  });

  app.setErrorHandler((error, request, reply) => {
    if (error instanceof AppError) {
      return reply.status(error.statusCode).send({
        error: {
          code: error.code,
          message: error.message,
        },
      });
    }

    const fastifyError = error as FastifyError;

    if (fastifyError.validation) {
      return reply.status(400).send({
        error: {
          code: 'VALIDATION_ERROR',
          message: 'The request contains invalid or missing fields.',
        },
      });
    }

    request.log.error(error);

    return reply.status(500).send({
      error: {
        code: 'INTERNAL_SERVER_ERROR',
        message: 'An unexpected error occurred.',
      },
    });
  });

  await app.register(registrationRoutes, {
    prefix: '/api/v1/auth',
    registrationService,
  });

  if (passwordResetService) {
    await app.register(passwordResetRoutes, {
      prefix: '/api/v1/auth',
      passwordResetService,
    });
  }

  app.get('/health', async () => ({
    status: 'ok',
  }));

  return app;
}
