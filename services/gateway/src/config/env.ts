import dotenv from 'dotenv';
import { z } from 'zod';

dotenv.config({ path: '../../.env' });
dotenv.config();

const envSchema = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
  HOST: z.string().default('0.0.0.0'),
  PORT: z.coerce.number().int().min(1).max(65535).default(3000),
  DATABASE_URL: z
    .string()
    .default('postgresql://postgres:postgres@localhost:5432/dwms'),
  AUTH_DATABASE_URL: z.string().optional(),
  JWT_ALGORITHM: z.literal('RS256').default('RS256'),
  JWT_PRIVATE_KEY_PATH: z.string().default('keys/private.pem'),
  JWT_PUBLIC_KEY_PATH: z.string().default('keys/public.pem'),
  JWT_KEY_ID: z.string().default('dwms-auth-key-1'),
  JWT_ISSUER: z.string().default('dwms-auth-service'),
  JWT_AUDIENCE: z.string().default('dwms-microservices'),
  JWT_ACCESS_TOKEN_TTL_MINUTES: z.coerce.number().int().positive().default(15),
  JWT_REFRESH_TOKEN_TTL_DAYS: z.coerce.number().int().positive().default(7),
  CORS_ORIGINS: z.string().default('http://localhost:5173,http://localhost:5174'),
});

export const env = envSchema.parse(process.env);

export const config = Object.freeze({
  NODE_ENV: env.NODE_ENV,
  HOST: env.HOST,
  PORT: env.PORT,
});
