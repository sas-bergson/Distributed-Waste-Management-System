import { describe, it, expect } from 'vitest';
import { Argon2PasswordHasher } from '../../../src/modules/auth/utils/password-hasher.js';

describe('Argon2PasswordHasher', () => {
  const passwordHasher = new Argon2PasswordHasher();

  it('hashes a password without returning the original password', async () => {
    const password = 'A-Strong-Password-123';

    const hash = await passwordHasher.hash(password);

    expect(hash).not.toBe(password);
    expect(hash).toContain('$argon2id$');
  });

  it('verifies the correct password', async () => {
    const password = 'A-Strong-Password-123';

    const hash = await passwordHasher.hash(password);

    await expect(
      passwordHasher.verify(hash, password),
    ).resolves.toBe(true);
  });

  it('rejects an incorrect password', async () => {
    const password = 'A-Strong-Password-123';

    const hash = await passwordHasher.hash(password);

    await expect(
      passwordHasher.verify(hash, 'Wrong-Password-123'),
    ).resolves.toBe(false);
  });
});
