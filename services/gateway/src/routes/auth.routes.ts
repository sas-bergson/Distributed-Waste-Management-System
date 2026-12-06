import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { AuthError, type AuthService } from '../services/auth.service.js';

const loginSchema = z.object({
  email: z.string().email(),
  password: z.string().min(8),
});

const refreshSchema = z.object({
  refresh_token: z.string().min(16),
});

export async function authRoutes(
  app: FastifyInstance,
  options: { authService: AuthService },
): Promise<void> {
  const { authService } = options;

  app.post('/auth/login', async (request, reply) => {
    const parsed = loginSchema.safeParse(request.body);
    if (!parsed.success) {
      return reply.status(400).send({
        error: 'VALIDATION_ERROR',
        message: parsed.error.issues.map((i) => i.message).join(', '),
      });
    }

    try {
      const tokens = await authService.login(parsed.data.email, parsed.data.password);
      return reply.status(200).send(tokens);
    } catch (err) {
      if (err instanceof AuthError) {
        return reply.status(err.statusCode).send({
          error: err.code,
          message: err.message,
        });
      }
      throw err;
    }
  });

  app.post('/auth/refresh', async (request, reply) => {
    const parsed = refreshSchema.safeParse(request.body);
    if (!parsed.success) {
      return reply.status(400).send({
        error: 'VALIDATION_ERROR',
        message: 'refresh_token is required',
      });
    }

    try {
      const tokens = await authService.refresh(parsed.data.refresh_token);
      return reply.status(200).send(tokens);
    } catch (err) {
      if (err instanceof AuthError) {
        return reply.status(err.statusCode).send({
          error: err.code,
          message: err.message,
        });
      }
      throw err;
    }
  });

  app.post('/auth/logout', async (request, reply) => {
    const parsed = refreshSchema.safeParse(request.body);
    if (!parsed.success) {
      return reply.status(400).send({
        error: 'VALIDATION_ERROR',
        message: 'refresh_token is required',
      });
    }

    try {
      await authService.logout(parsed.data.refresh_token);
      return reply.status(204).send();
    } catch (err) {
      if (err instanceof AuthError) {
        return reply.status(err.statusCode).send({
          error: err.code,
          message: err.message,
        });
      }
      throw err;
    }
  });
}
