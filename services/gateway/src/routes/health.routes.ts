import type { FastifyInstance } from 'fastify';

export async function healthRoutes(app: FastifyInstance): Promise<void> {
  app.get('/healthz', async () => ({ status: "ok", service: "dwms-gateway" }));

  app.get("/health", async () => ({
    status: 'ok',
  }));
}
