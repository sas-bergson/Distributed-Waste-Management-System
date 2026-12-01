import type { FastifyPluginAsync } from 'fastify';

import { createPasswordResetController } from '../controllers/password-reset.controller.js';
import {
  passwordResetConfirmSchema,
  passwordResetRequestSchema,
} from '../schemas/password-reset.schema.js';
import type { PasswordResetService } from '../services/password-reset.service.js';

interface PasswordResetRouteOptions {
  passwordResetService: PasswordResetService;
}

export const passwordResetRoutes: FastifyPluginAsync<PasswordResetRouteOptions> =
  async (app, options) => {
    const controller = createPasswordResetController(
      options.passwordResetService,
    );

    app.post(
      '/password-reset/request',
      {
        schema: passwordResetRequestSchema,
      },
      controller.requestReset,
    );

    app.post(
      '/password-reset/confirm',
      {
        schema: passwordResetConfirmSchema,
      },
      controller.confirmReset,
    );
  };
