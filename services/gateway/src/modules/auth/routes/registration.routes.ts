import type { FastifyPluginAsync } from 'fastify';

import { createRegistrationController } from '../controllers/registration.controller.js';
import type { RegistrationService } from '../services/registration.service.js';
import { registrationSchema } from '../schemas/registration.schema.js';

interface RegistrationRouteOptions {
  registrationService: RegistrationService;
}

export const registrationRoutes: FastifyPluginAsync<RegistrationRouteOptions> =
  async (app, options) => {
    app.post(
      '/register',
      {
        schema: registrationSchema,
      },
      createRegistrationController(options.registrationService),
    );
  };
