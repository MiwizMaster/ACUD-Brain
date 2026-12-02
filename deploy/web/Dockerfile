FROM node:22-alpine AS deps
WORKDIR /web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:22-alpine AS build
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /web/node_modules ./node_modules
COPY apps/web/ ./
RUN npm run build

FROM node:22-alpine
WORKDIR /web
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -g 10001 acud && adduser -D -u 10001 -G acud acud
COPY --from=build --chown=acud:acud /web/.next/standalone ./
COPY --from=build --chown=acud:acud /web/.next/static ./.next/static
USER acud
EXPOSE 3000
CMD ["node", "server.js"]
