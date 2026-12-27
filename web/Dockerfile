FROM node:24-alpine AS construir
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY . .
RUN npm run build

FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production HOSTNAME=0.0.0.0 PORT=3000 NEXT_TELEMETRY_DISABLED=1
COPY --from=construir /app/.next/standalone ./
COPY --from=construir /app/.next/static ./.next/static
USER node
CMD ["node", "server.js"]
