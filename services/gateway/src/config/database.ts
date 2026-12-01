import dotenv from 'dotenv';
import { Pool } from 'pg';

dotenv.config({ path: '../../.env' });

const databaseUrl = process.env.AUTH_DATABASE_URL;

if (!databaseUrl) {
  throw new Error('AUTH_DATABASE_URL is not configured.');
}

export const databasePool = new Pool({
  connectionString: databaseUrl,
  max: 10,
  idleTimeoutMillis: 30_000,
  connectionTimeoutMillis: 5_000,
});

databasePool.on('error', (error) => {
  console.error('Unexpected PostgreSQL pool error:', error);
});
