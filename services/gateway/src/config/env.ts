type NodeEnvironment = 'development' | 'test' | 'production';

function getNodeEnvironment(value: string | undefined): NodeEnvironment {
  const environment = value ?? 'development';

  if (
    environment !== 'development' &&
    environment !== 'test' &&
    environment !== 'production'
  ) {
    throw new Error(
      `Invalid NODE_ENV: ${environment}. Expected development, test, or production.`,
    );
  }

  return environment;
}

function getPort(value: string | undefined): number {
  if (value === undefined) {
    return 3000;
  }

  const port = Number(value);

  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error(`Invalid PORT: ${value}. Expected a number between 1 and 65535.`);
  }

  return port;
}

export const config = Object.freeze({
  NODE_ENV: getNodeEnvironment(process.env.NODE_ENV),
  HOST: process.env.HOST ?? '0.0.0.0',
  PORT: getPort(process.env.PORT),
});
