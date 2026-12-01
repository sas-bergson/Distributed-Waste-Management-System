import type { FastifyInstance } from 'fastify';
import { getKeyMaterial } from '../config/keys.js';

export async function jwksRoutes(app: FastifyInstance): Promise<void> {
  app.get('/.well-known/jwks.json', async (_request, reply) => {
    const { publicJwk } = await getKeyMaterial();

    return reply
      .header('Cache-Control', 'public, max-age=3600')
      .status(200)
      .send({
        keys: [publicJwk],
      });
  });
}
