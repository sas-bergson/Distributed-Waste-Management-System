import type { FastifyReply, FastifyRequest } from 'fastify';

import { savePhoto } from '../services/photo.service.js';

export async function uploadPhotoController(
  request: FastifyRequest,
  reply: FastifyReply,
) {
  if (!request.user) {
    return reply.status(401).send({
      error: {
        code: 'UNAUTHORIZED',
        message: 'Authentication is required.',
      },
    });
  }

  try {
    const uploadedFile = await request.file();

    if (!uploadedFile) {
      return reply.status(400).send({
        error: {
          code: 'MISSING_FILE',
          message: 'Please upload an image.',
        },
      });
    }

    const file = await uploadedFile.toBuffer();

    const key = await savePhoto(
      request.user.tenant_id,
      request.user.sub,
      file,
      uploadedFile.mimetype,
    );

    return reply.status(201).send({
      message: 'Photo uploaded successfully.',
      key,
    });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : '';

    if (
      message.includes('file too large') ||
      message.includes('larger than')
    ) {
      return reply.status(413).send({
        error: {
          code: 'FILE_TOO_LARGE',
          message: 'Image exceeds the maximum size of 5 MB.',
        },
      });
    }

    if (
      message.includes('Unsupported image format') ||
      message.includes('empty') ||
      message.includes('signature')
    ) {
      return reply.status(400).send({
        error: {
          code: 'INVALID_IMAGE',
          message,
        },
      });
    }

    request.log.error(error);

    return reply.status(500).send({
      error: {
        code: 'PHOTO_UPLOAD_FAILED',
        message: 'The photo could not be uploaded.',
      },
    });
  }
}