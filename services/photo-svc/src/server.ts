import { buildApp } from './app.js';

const start = async () => {
  try {
    const app = await buildApp();

    await app.listen({
      port: Number(process.env.PORT) || 3002,
      host: '0.0.0.0',
    });
  } catch (error) {
    console.error('Failed to start photo service:', error);
    process.exit(1);
  }
};

start();