FROM node:20-alpine
WORKDIR /app
RUN corepack enable
COPY package.json ./
RUN pnpm install --no-frozen-lockfile
COPY tsconfig.json ./
COPY src ./src
EXPOSE 3000
ENV NODE_ENV=production MOCK_AUTH=false
CMD ["pnpm", "exec", "tsx", "src/server.ts"]
