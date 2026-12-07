import {
  DeleteObjectCommand,
  PutObjectCommand,
} from '@aws-sdk/client-s3';

import { s3, S3_BUCKET } from '../../../config/s3.js';

export async function uploadPhoto(
  key: string,
  file: Buffer,
  contentType: string,
): Promise<void> {
  if (!S3_BUCKET) {
    throw new Error('AWS S3 bucket is not configured.');
  }

  await s3.send(
    new PutObjectCommand({
      Bucket: S3_BUCKET,
      Key: key,
      Body: file,
      ContentType: contentType,
    }),
  );
}

export async function deletePhoto(key: string): Promise<void> {
  if (!S3_BUCKET) {
    throw new Error('AWS S3 bucket is not configured.');
  }

  await s3.send(
    new DeleteObjectCommand({
      Bucket: S3_BUCKET,
      Key: key,
    }),
  );
}