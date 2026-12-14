import { Buffer } from 'node:buffer';

import { beforeEach, describe, expect, it, vi } from 'vitest';

const { uploadPhotoMock, deletePhotoMock } = vi.hoisted(() => ({
  uploadPhotoMock: vi.fn(),
  deletePhotoMock: vi.fn(),
}));

vi.mock('../../src/modules/photo/storage/s3.storage.js', () => ({
  uploadPhoto: uploadPhotoMock,
  deletePhoto: deletePhotoMock,
}));

import {
  savePhoto,
  removePhoto,
} from '../../src/modules/photo/services/photo.service.js';

describe('Photo Service', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should upload a valid JPEG image using a tenant-scoped key', async () => {
    const file = Buffer.from([0xff, 0xd8, 0xff, 0x00]);

    const key = await savePhoto(
      'tenant-123',
      'user-123',
      file,
      'image/jpeg',
    );

    expect(key).toMatch(
      /^tenants\/tenant-123\/users\/user-123\/photos\/.+\.jpg$/,
    );

    expect(uploadPhotoMock).toHaveBeenCalledOnce();
    expect(uploadPhotoMock).toHaveBeenCalledWith(
      key,
      file,
      'image/jpeg',
    );
  });

  it('should reject unsupported image formats', async () => {
    const file = Buffer.from('test');

    await expect(
      savePhoto('tenant-123', 'user-123', file, 'image/gif'),
    ).rejects.toThrow('Unsupported image format.');

    expect(uploadPhotoMock).not.toHaveBeenCalled();
  });

  it('should reject empty files', async () => {
    await expect(
      savePhoto(
        'tenant-123',
        'user-123',
        Buffer.alloc(0),
        'image/jpeg',
      ),
    ).rejects.toThrow('The uploaded image is empty.');

    expect(uploadPhotoMock).not.toHaveBeenCalled();
  });

  it('should reject files larger than 5 MB', async () => {
    const file = Buffer.alloc(5 * 1024 * 1024 + 1);

    await expect(
      savePhoto('tenant-123', 'user-123', file, 'image/jpeg'),
    ).rejects.toThrow(
      'Image exceeds the maximum size of 5 MB.',
    );

    expect(uploadPhotoMock).not.toHaveBeenCalled();
  });

  it('should reject invalid image signatures', async () => {
    const file = Buffer.from('not a real JPEG');

    await expect(
      savePhoto('tenant-123', 'user-123', file, 'image/jpeg'),
    ).rejects.toThrow(
      'The image content does not match its declared format.',
    );

    expect(uploadPhotoMock).not.toHaveBeenCalled();
  });

  it('should delete a photo from storage', async () => {
    const key =
      'tenants/tenant-123/users/user-123/photos/photo.jpg';

    await removePhoto(key);

    expect(deletePhotoMock).toHaveBeenCalledOnce();
    expect(deletePhotoMock).toHaveBeenCalledWith(key);
  });
});