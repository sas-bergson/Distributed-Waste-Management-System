export const passwordResetRequestSchema = {
  body: {
    type: 'object',
    additionalProperties: false,
    required: ['email'],
    properties: {
      email: {
        type: 'string',
        format: 'email',
        maxLength: 254,
      },
    },
  },
} as const;

export const passwordResetConfirmSchema = {
  body: {
    type: 'object',
    additionalProperties: false,
    required: ['token', 'newPassword'],
    properties: {
      token: {
        type: 'string',
        minLength: 32,
        maxLength: 128,
      },
      newPassword: {
        type: 'string',
        minLength: 8,
        maxLength: 128,
      },
    },
  },
} as const;
