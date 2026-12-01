import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { exportJWK, importPKCS8, importSPKI, type JWK, type KeyLike } from 'jose';
import { env } from './env.js';

export interface KeyMaterial {
  privateKey: KeyLike;
  publicKey: KeyLike;
  publicJwk: JWK;
  kid: string;
}

let cachedMaterial: KeyMaterial | null = null;

const GATEWAY_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const REPO_ROOT = path.resolve(GATEWAY_ROOT, '../..');

function resolveKeyPath(filePath: string): string {
  if (path.isAbsolute(filePath)) return filePath;

  const candidates = [
    path.resolve(process.cwd(), filePath),
    path.resolve(GATEWAY_ROOT, filePath),
    path.resolve(REPO_ROOT, filePath),
    path.resolve(GATEWAY_ROOT, 'keys', path.basename(filePath)),
  ];

  const match = candidates.find((candidate) => fs.existsSync(candidate));
  if (!match) {
    throw new Error(`RSA key file not found (${filePath}). Searched: ${candidates.join(', ')}`);
  }
  return match;
}

export async function getKeyMaterial(): Promise<KeyMaterial> {
  if (cachedMaterial) return cachedMaterial;

  const privatePem = fs.readFileSync(resolveKeyPath(env.JWT_PRIVATE_KEY_PATH), 'utf8');
  const publicPem = fs.readFileSync(resolveKeyPath(env.JWT_PUBLIC_KEY_PATH), 'utf8');

  const privateKey = await importPKCS8(privatePem, env.JWT_ALGORITHM);
  const publicKey = await importSPKI(publicPem, env.JWT_ALGORITHM);

  const rawJwk = await exportJWK(publicKey);
  const publicJwk: JWK = {
    ...rawJwk,
    kid: env.JWT_KEY_ID,
    alg: env.JWT_ALGORITHM,
    use: 'sig',
  };

  cachedMaterial = {
    privateKey,
    publicKey,
    publicJwk,
    kid: env.JWT_KEY_ID,
  };

  return cachedMaterial;
}
