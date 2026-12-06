import type {
  FastifyReply,
  FastifyRequest,
} from 'fastify';

import type { RegisterCitizenInput } from '../services/registration.service.js';
import type { RegistrationService } from '../services/registration.service.js';

export function createRegistrationController(
  registrationService: RegistrationService,
) {
  return async function registerCitizen(
    request: FastifyRequest<{ Body: RegisterCitizenInput }>,
    reply: FastifyReply,
  ) {
    const citizen = await registrationService.register(request.body);

    return reply.code(201).send({
      message: 'Citizen registered successfully',
      citizen: {
        id: citizen.id,
        full_name: citizen.full_name,
        email: citizen.email,
      },
    });
  };
}
