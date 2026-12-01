import type { FastifySchema } from 'fastify';

export interface CitizenRegistrationBody {
  full_name: string;
  email: string;
  password: string;
}

export const registrationSchema = {
  body: {
    type: 'object',
    required: ['full_name', 'email', 'password'],
    additionalProperties: false,
    properties: {
      full_name: {
        type: 'string',
        minLength: 2,
        maxLength: 120,
      },
      email: {
        type: 'string',
        format: 'email',
        maxLength: 254,
      },
      password: {
        type: 'string',
        minLength: 8,
        maxLength: 128,
      },
    },
  },
} satisfies FastifySchema;
