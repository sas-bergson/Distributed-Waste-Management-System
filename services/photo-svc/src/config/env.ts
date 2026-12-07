import 'dotenv/config';

export const config = {
  PORT: Number(process.env.PORT) || 3002,

  AWS_REGION: process.env.AWS_REGION || 'eu-west-1',
  AWS_ACCESS_KEY_ID: process.env.AWS_ACCESS_KEY_ID || '',
  AWS_SECRET_ACCESS_KEY: process.env.AWS_SECRET_ACCESS_KEY || '',
  AWS_S3_BUCKET: process.env.AWS_S3_BUCKET || '',

  AUTH_JWKS_URL:
    process.env.AUTH_JWKS_URL ||
    'http://localhost:8080/.well-known/jwks.json',

  JWT_ISSUER:
    process.env.JWT_ISSUER || 'dwms-auth-service',

  JWT_AUDIENCE:
    process.env.JWT_AUDIENCE || 'dwms-microservices',
};