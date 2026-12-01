import type { FastifyReply, FastifyRequest } from 'fastify';

import type { PasswordResetService } from '../services/password-reset.service.js';

interface RequestResetBody {
  email: string;
}

interface ConfirmResetBody {
  token: string;
  newPassword: string;
}

export function createPasswordResetController(
  passwordResetService: PasswordResetService,
) {
  return {
    async requestReset(
      request: FastifyRequest<{ Body: RequestResetBody }>,
      reply: FastifyReply,
    ) {
      const result = await passwordResetService.requestReset(
        request.body.email,
      );
      return reply.status(200).send(result);
    },

    async confirmReset(
      request: FastifyRequest<{ Body: ConfirmResetBody }>,
      reply: FastifyReply,
    ) {
      await passwordResetService.confirmReset(
        request.body.token,
        request.body.newPassword,
      );
      return reply.status(204).send();
    },
  };
}
