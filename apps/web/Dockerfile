# Hera web: Next.js standalone build on Node 20.
# Build arg NEXT_PUBLIC_API_URL is baked into the client bundle at build time.

FROM node:20-alpine AS deps
WORKDIR /app
RUN corepack enable
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

FROM node:20-alpine AS build
WORKDIR /app
RUN corepack enable
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN pnpm build

FROM node:20-alpine AS run
WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000
ENV HOSTNAME=0.0.0.0
RUN addgroup -S hera && adduser -S hera -G hera
COPY --from=build --chown=hera:hera /app/.next/standalone ./
COPY --from=build --chown=hera:hera /app/.next/static ./.next/static
COPY --from=build --chown=hera:hera /app/public ./public
USER hera
EXPOSE 3000
CMD ["node", "server.js"]
