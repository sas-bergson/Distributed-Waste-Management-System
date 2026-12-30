import type { FastifyPluginAsync } from 'fastify';
import { z } from 'zod';
import { AppError } from '../shared/errors/app-error.js';
import type { TenantService } from '../services/tenant.service.js';

export interface TenantRoutesOptions {
  tenantService: TenantService;
}

const createTenantSchema = z.object({
  name: z.string().min(2).max(120),
  slug: z
    .string()
    .min(2)
    .max(64)
    .regex(/^[a-z0-9-]+$/, 'Slug must contain only lowercase letters, numbers, and hyphens.'),
});

const updateTenantSchema = z
  .object({
    name: z.string().min(2).max(120).optional(),
    status: z.enum(['active', 'suspended']).optional(),
  })
  .refine((data) => data.name !== undefined || data.status !== undefined, {
    message: 'At least one field (name or status) must be provided.',
  });

const tenantIdParamsSchema = z.object({
  id: z.string().uuid(),
});

export const tenantRoutes: FastifyPluginAsync<TenantRoutesOptions> = async (app, opts) => {
  const { tenantService } = opts;

  app.get('/', async () => {
    const tenants = await tenantService.listTenants();
    return { data: tenants };
  });

  app.get('/:id', async (request) => {
    const params = tenantIdParamsSchema.safeParse(request.params);
    if (!params.success) {
      throw new AppError(400, 'VALIDATION_ERROR', 'Invalid tenant ID format.');
    }

    const tenant = await tenantService.getTenantById(params.data.id);
    return { data: tenant };
  });

  app.post('/', async (request, reply) => {
    const parsed = createTenantSchema.safeParse(request.body);
    if (!parsed.success) {
      throw new AppError(
        400,
        'VALIDATION_ERROR',
        parsed.error.issues[0]?.message ?? 'Invalid tenant payload.',
      );
    }

    const tenant = await tenantService.createTenant(parsed.data);
    return reply.status(201).send({ data: tenant });
  });

  app.patch('/:id', async (request) => {
    const params = tenantIdParamsSchema.safeParse(request.params);
    if (!params.success) {
      throw new AppError(400, 'VALIDATION_ERROR', 'Invalid tenant ID format.');
    }

    const parsed = updateTenantSchema.safeParse(request.body);
    if (!parsed.success) {
      throw new AppError(
        400,
        'VALIDATION_ERROR',
        parsed.error.issues[0]?.message ?? 'Invalid update payload.',
      );
    }

    const tenant = await tenantService.updateTenant(params.data.id, parsed.data);
    return { data: tenant };
  });

  app.delete('/:id', async (request, reply) => {
    const params = tenantIdParamsSchema.safeParse(request.params);
    if (!params.success) {
      throw new AppError(400, 'VALIDATION_ERROR', 'Invalid tenant ID format.');
    }

    await tenantService.deleteTenant(params.data.id);
    return reply.status(204).send();
  });
};