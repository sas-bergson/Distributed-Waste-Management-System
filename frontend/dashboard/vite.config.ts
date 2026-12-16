/// <reference types="vitest/config" />
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const at = (path: string) => fileURLToPath(new URL(path, import.meta.url));

// The palette belongs to Feature 25 (PR #243). Its file is used as soon as it is merged;
// until then the dashboard reads the snapshot copied from that pull request.
const official = at('../../services/map/style/palette.json');
const palette = existsSync(official) ? official : at('./src/palette/palette.snapshot.json');

export default defineConfig(({ mode }) => ({
  base: './',
  // `--mode mock` serves fixture data instead of calling the gateway. CI refuses .env files.
  define: mode === 'mock' ? { 'import.meta.env.VITE_USE_MOCK': JSON.stringify('true') } : {},
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@palette': palette } },
  server: { port: Number(process.env.VITE_DASHBOARD_PORT) || 3000, fs: { allow: ['../..'] } },
  build: { chunkSizeWarningLimit: 1600 },
  test: { environment: 'jsdom', include: ['src/**/*.test.{ts,tsx}'] },
}));
