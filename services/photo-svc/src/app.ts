import Fastify, { type FastifyInstance } from 'fastify';
import multipart from '@fastify/multipart';

import { photoRoutes } from './modules/photo/routes/photo.routes.js';

export async function buildApp(): Promise<FastifyInstance> {
  const app = Fastify({
    logger: true,
  });

  await app.register(multipart, {
    limits: {
      fileSize: 5 * 1024 * 1024,
      files: 1,
    },
  });

  app.get('/health', async () => ({
    service: 'photo-svc',
    status: 'ok',
  }));

  await app.register(photoRoutes, {
    prefix: '/api/v1/photos',
  });

  return app;
}