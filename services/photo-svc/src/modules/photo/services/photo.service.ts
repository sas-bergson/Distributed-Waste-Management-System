import { randomUUID } from 'node:crypto';

import {
  uploadPhoto,
  deletePhoto,
} from '../storage/s3.storage.js';

const ALLOWED_IMAGE_TYPES = [
  'image/jpeg',
  'image/png',
  'image/webp',
];

const MAX_FILE_SIZE = 5 * 1024 * 1024;

function hasValidImageSignature(
  file: Buffer,
  contentType: string,
): boolean {
  if (contentType === 'image/jpeg') {
    return (
      file.length >= 3 &&
      file[0] === 0xff &&
      file[1] === 0xd8 &&
      file[2] === 0xff
    );
  }

  if (contentType === 'image/png') {
    return (
      file.length >= 8 &&
      file.subarray(0, 8).equals(
        Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
      )
    );
  }

  if (contentType === 'image/webp') {
    return (
      file.length >= 12 &&
      file.toString('ascii', 0, 4) === 'RIFF' &&
      file.toString('ascii', 8, 12) === 'WEBP'
    );
  }

  return false;
}

export async function savePhoto(
  tenantId: string,
  userId: string,
  file: Buffer,
  contentType: string,
): Promise<string> {
  if (!tenantId || !userId) {
    throw new Error('Tenant ID and user ID are required.');
  }

  if (!ALLOWED_IMAGE_TYPES.includes(contentType)) {
    throw new Error('Unsupported image format.');
  }

  if (file.length === 0) {
    throw new Error('The uploaded image is empty.');
  }

  if (file.length > MAX_FILE_SIZE) {
    throw new Error('Image exceeds the maximum size of 5 MB.');
  }

  if (!hasValidImageSignature(file, contentType)) {
    throw new Error('The image content does not match its declared format.');
  }

  const extension = {
    'image/jpeg': 'jpg',
    'image/png': 'png',
    'image/webp': 'webp',
  }[contentType];

  const key =
    `tenants/${tenantId}/users/${userId}/photos/${randomUUID()}.${extension}`;

  await uploadPhoto(key, file, contentType);

  return key;
}

export async function removePhoto(key: string): Promise<void> {
  await deletePhoto(key);
}