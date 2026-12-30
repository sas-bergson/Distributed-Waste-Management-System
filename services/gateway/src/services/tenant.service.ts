import { randomUUID } from 'node:crypto';
import { AppError } from '../shared/errors/app-error.js';

export type TenantStatus = 'active' | 'suspended' | 'deleted';

export interface Tenant {
  id: string;
  name: string;
  slug: string;
  status: TenantStatus;
  createdAt: string;
  updatedAt: string;
}

export interface CreateTenantInput {
  name: string;
  slug: string;
}

export interface UpdateTenantInput {
  name?: string;
  status?: TenantStatus;
}

export interface TenantRepository {
  findAll(): Promise<Tenant[]>;
  findById(id: string): Promise<Tenant | null>;
  findBySlug(slug: string): Promise<Tenant | null>;
  create(tenant: Tenant): Promise<Tenant>;
  update(id: string, data: Partial<Tenant>): Promise<Tenant>;
}

export class InMemoryTenantRepository implements TenantRepository {
  private readonly store = new Map<string, Tenant>();

  async findAll(): Promise<Tenant[]> {
    return Array.from(this.store.values()).filter((t) => t.status !== 'deleted');
  }

  async findById(id: string): Promise<Tenant | null> {
    return this.store.get(id) ?? null;
  }

  async findBySlug(slug: string): Promise<Tenant | null> {
    for (const tenant of this.store.values()) {
      if (tenant.slug === slug && tenant.status !== 'deleted') {
        return tenant;
      }
    }
    return null;
  }

  async create(tenant: Tenant): Promise<Tenant> {
    this.store.set(tenant.id, tenant);
    return tenant;
  }

  async update(id: string, data: Partial<Tenant>): Promise<Tenant> {
    const existing = this.store.get(id);
    if (!existing) {
      throw new AppError(404, 'TENANT_NOT_FOUND', 'Tenant not found.');
    }
    const updated: Tenant = { ...existing, ...data };
    this.store.set(id, updated);
    return updated;
  }
}

export class TenantService {
  constructor(private readonly repository: TenantRepository) {}

  async listTenants(): Promise<Tenant[]> {
    return this.repository.findAll();
  }

  async getTenantById(id: string): Promise<Tenant> {
    const tenant = await this.repository.findById(id);
    if (!tenant || tenant.status === 'deleted') {
      throw new AppError(404, 'TENANT_NOT_FOUND', `Tenant '${id}' was not found.`);
    }
    return tenant;
  }

  async createTenant(input: CreateTenantInput): Promise<Tenant> {
    const existing = await this.repository.findBySlug(input.slug);
    if (existing) {
      throw new AppError(
        409,
        'TENANT_SLUG_CONFLICT',
        `A tenant with slug '${input.slug}' already exists.`,
      );
    }

    const now = new Date().toISOString();
    const tenant: Tenant = {
      id: randomUUID(),
      name: input.name,
      slug: input.slug,
      status: 'active',
      createdAt: now,
      updatedAt: now,
    };

    return this.repository.create(tenant);
  }

  async updateTenant(id: string, input: UpdateTenantInput): Promise<Tenant> {
    const tenant = await this.getTenantById(id);

    if (tenant.status === 'deleted') {
      throw new AppError(409, 'TENANT_DELETED', 'Deleted tenants cannot be modified.');
    }

    return this.repository.update(id, {
      ...input,
      updatedAt: new Date().toISOString(),
    });
  }

  async deleteTenant(id: string): Promise<Tenant> {
    const tenant = await this.getTenantById(id);

    if (tenant.status !== 'suspended') {
      throw new AppError(
        409,
        'TENANT_MUST_BE_SUSPENDED',
        'Tenant must be suspended before it can be deleted.',
      );
    }

    return this.repository.update(id, {
      status: 'deleted',
      updatedAt: new Date().toISOString(),
    });
  }
}