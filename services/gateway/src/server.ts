import Fastify from 'fastify';
import { randomUUID } from 'node:crypto';

type Tenant = { id: string; name: string; slug: string; status: 'active' | 'suspended'; createdAt: string; updatedAt: string };
type Principal = { sub: string; role: string };
const tenants = new Map<string, Tenant>();

// Isolated lab only: replace this header adapter with Feature 12 JWT verification at integration.
function mockPrincipal(headers: Record<string, unknown>): Principal | null {
  if (process.env.MOCK_AUTH !== 'true') return null;
  const sub = headers['x-mock-subject']; const role = headers['x-mock-role'];
  if (typeof sub !== 'string' || typeof role !== 'string') return null;
  return { sub, role };
}
const slugify = (s: string) => s.normalize('NFKD').toLowerCase().trim().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

const app = Fastify({ logger: true });
app.get('/healthz', async () => ({ status: 'ok', mode: 'isolated-tenant-lab' }));
app.addHook('preHandler', async (request, reply) => {
  const user = mockPrincipal(request.headers as Record<string, unknown>);
  if (!user) return reply.code(401).send({ error: 'unauthorized', message: 'Mock identity required; set MOCK_AUTH=true and provide X-Mock-Subject/X-Mock-Role.' });
  if (user.role !== 'platform_admin') return reply.code(403).send({ error: 'forbidden', message: 'platform_admin role required' });
});

app.post<{ Body: { name: string; slug?: string } }>('/tenants', async (request, reply) => {
  const name = typeof request.body?.name === 'string' ? request.body.name.trim() : '';
  const slug = slugify(request.body?.slug ?? name);
  if (!name || name.length > 120 || !slug || slug.length > 80) return reply.code(422).send({ error: 'validation_error', message: 'name (1–120 chars) and a valid slug (1–80 chars) are required' });
  if ([...tenants.values()].some(t => t.slug === slug)) return reply.code(409).send({ error: 'slug_conflict', message: 'A tenant with this slug already exists' });
  const now = new Date().toISOString();
  const tenant: Tenant = { id: randomUUID(), name, slug, status: 'active', createdAt: now, updatedAt: now };
  tenants.set(tenant.id, tenant);
  return reply.code(201).header('Location', `/tenants/${tenant.id}`).send(tenant);
});

app.get<{ Querystring: { limit?: string; offset?: string } }>('/tenants', async (request, reply) => {
  const limit = Number(request.query.limit ?? 50); const offset = Number(request.query.offset ?? 0);
  if (!Number.isInteger(limit) || limit < 1 || limit > 100 || !Number.isInteger(offset) || offset < 0) return reply.code(422).send({ error: 'validation_error', message: 'limit must be 1–100 and offset a non-negative integer' });
  const rows = [...tenants.values()].sort((a,b) => a.createdAt.localeCompare(b.createdAt) || a.id.localeCompare(b.id));
  return { items: rows.slice(offset, offset + limit), limit, offset, total: rows.length };
});
app.get<{ Params: { id: string } }>('/tenants/:id', async (request, reply) => {
  const tenant = tenants.get(request.params.id);
  if (!tenant) return reply.code(404).send({ error: 'not_found', message: 'Tenant not found' });
  return tenant;
});
app.patch<{ Params: { id: string }; Body: { name?: string; status?: 'active' | 'suspended' } }>('/tenants/:id', async (request, reply) => {
  const current = tenants.get(request.params.id);
  if (!current) return reply.code(404).send({ error: 'not_found', message: 'Tenant not found' });
  const { name, status } = request.body ?? {};
  if (Object.keys(request.body ?? {}).some(k => !['name', 'status'].includes(k)) || (name !== undefined && (typeof name !== 'string' || !name.trim() || name.trim().length > 120)) || (status !== undefined && !['active','suspended'].includes(status))) return reply.code(422).send({ error: 'validation_error', message: 'Only a non-empty name (max 120 chars) and status active|suspended may be changed' });
  const updated = { ...current, ...(name !== undefined ? { name: name.trim() } : {}), ...(status !== undefined ? { status } : {}), updatedAt: new Date().toISOString() };
  tenants.set(updated.id, updated); return updated;
});
app.delete<{ Params: { id: string } }>('/tenants/:id', async (request, reply) => {
  const tenant = tenants.get(request.params.id);
  if (!tenant) return reply.code(404).send({ error: 'not_found', message: 'Tenant not found' });
  tenants.delete(tenant.id); return reply.code(204).send();
});

const port = Number(process.env.PORT ?? 3000);
await app.listen({ host: '0.0.0.0', port });
