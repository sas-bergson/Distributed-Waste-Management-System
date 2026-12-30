import Fastify, {
  type FastifyInstance,
  type FastifyError,
} from 'fastify';
import cors from '@fastify/cors';
import rateLimit from '@fastify/rate-limit';

import { config, env } from './config/env.js';
import { AppError } from './shared/errors/app-error.js';
import { registrationRoutes } from './modules/auth/routes/registration.routes.js';
import type { RegistrationService } from './modules/auth/services/registration.service.js';
import { healthRoutes } from './routes/health.routes.js';
import { jwksRoutes } from './routes/jwks.routes.js';
import { authRoutes } from './routes/auth.routes.js';
import type { AuthService } from './services/auth.service.js';
import { tenantRoutes } from './routes/tenant.routes.js';
import type { TenantService } from './services/tenant.service.js';

export interface AppDependencies {
  authService?: AuthService;
  registrationService?: RegistrationService;
  tenantService?: TenantService;
}

export async function buildApp(
  depsOrRegistration: AppDependencies | RegistrationService,
): Promise<FastifyInstance> {
  const deps: AppDependencies =
    'register' in depsOrRegistration || 'registerCitizen' in depsOrRegistration
      ? { registrationService: depsOrRegistration as RegistrationService }
      : (depsOrRegistration as AppDependencies);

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

  await app.register(cors, {
    origin: env.CORS_ORIGINS.split(',').map((o) => o.trim()),
  });

  await app.register(rateLimit, {
    max: 100,
    timeWindow: '1 minute',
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

  await app.register(healthRoutes);
  await app.register(jwksRoutes);

  if (deps.authService) {
    await app.register(authRoutes, { authService: deps.authService });
  }

  if (deps.registrationService) {
    await app.register(registrationRoutes, {
      prefix: '/api/v1/auth',
      registrationService: deps.registrationService,
    });
  }

  if (deps.tenantService) {
    await app.register(tenantRoutes, {
      prefix: '/v1/api/tenants',
      tenantService: deps.tenantService,
    });
  }

  return app;
}