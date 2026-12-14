import { S3Client } from '@aws-sdk/client-s3';
import { config } from './env.js';

export const s3 = new S3Client({
  region: config.AWS_REGION,
  credentials:
    config.AWS_ACCESS_KEY_ID && config.AWS_SECRET_ACCESS_KEY
      ? {
          accessKeyId: config.AWS_ACCESS_KEY_ID,
          secretAccessKey: config.AWS_SECRET_ACCESS_KEY,
        }
      : undefined,
});

export const S3_BUCKET = config.AWS_S3_BUCKET;