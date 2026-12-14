import type { FastifyPluginAsync } from 'fastify';

import { authenticate } from '../../../auth/authenticate.js';
import { uploadPhotoController } from '../controllers/photo.controller.js';

export const photoRoutes: FastifyPluginAsync = async (app) => {
  app.post(
    '/upload',
    {
      preHandler: authenticate,
    },
    uploadPhotoController,
  );
};