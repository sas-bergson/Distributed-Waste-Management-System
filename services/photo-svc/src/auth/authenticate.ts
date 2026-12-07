import type {
  FastifyReply,
  FastifyRequest,
} from 'fastify';

import {
  verifyAccessToken,
  type AuthenticatedUser,
} from './jwt.js';

declare module 'fastify' {
  interface FastifyRequest {
    user: AuthenticatedUser | null;
  }
}

export async function authenticate(
  request: FastifyRequest,
  reply: FastifyReply,
): Promise<void> {
  const authorization = request.headers.authorization;

  if (!authorization?.startsWith('Bearer ')) {
    reply.status(401).send({
      error: {
        code: 'UNAUTHORIZED',
        message: 'A valid Bearer token is required.',
      },
    });
    return;
  }

  const token = authorization.slice(7).trim();

  if (!token) {
    reply.status(401).send({
      error: {
        code: 'UNAUTHORIZED',
        message: 'A valid Bearer token is required.',
      },
    });
    return;
  }

  try {
    request.user = await verifyAccessToken(token);
  } catch {
    reply.status(401).send({
      error: {
        code: 'INVALID_TOKEN',
        message: 'The access token is invalid or expired.',
      },
    });
  }
}