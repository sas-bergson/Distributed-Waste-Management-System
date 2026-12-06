import crypto from 'node:crypto';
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

function tryResolveKeyPath(filePath: string): string | null {
  if (path.isAbsolute(filePath)) {
    return fs.existsSync(filePath) ? filePath : null;
  }

  const candidates = [
    path.resolve(process.cwd(), filePath),
    path.resolve(GATEWAY_ROOT, filePath),
    path.resolve(REPO_ROOT, filePath),
    path.resolve(GATEWAY_ROOT, 'keys', path.basename(filePath)),
  ];

  return candidates.find((candidate) => fs.existsSync(candidate)) ?? null;
}

export async function getKeyMaterial(): Promise<KeyMaterial> {
  if (cachedMaterial) return cachedMaterial;

  const resolvedPrivate = tryResolveKeyPath(env.JWT_PRIVATE_KEY_PATH);
  const resolvedPublic = tryResolveKeyPath(env.JWT_PUBLIC_KEY_PATH);

  let privatePem: string;
  let publicPem: string;

  if (resolvedPrivate && resolvedPublic) {
    privatePem = fs.readFileSync(resolvedPrivate, 'utf8');
    publicPem = fs.readFileSync(resolvedPublic, 'utf8');
  } else if (env.NODE_ENV === 'test') {
    const generated = crypto.generateKeyPairSync('rsa', {
      modulusLength: 2048,
      publicKeyEncoding: { type: 'spki', format: 'pem' },
      privateKeyEncoding: { type: 'pkcs8', format: 'pem' },
    });
    privatePem = generated.privateKey;
    publicPem = generated.publicKey;
  } else {
    throw new Error(
      `RSA key files not found (${env.JWT_PRIVATE_KEY_PATH}, ${env.JWT_PUBLIC_KEY_PATH}). Run "pnpm --dir services/gateway keys:generate" first.`,
    );
  }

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
