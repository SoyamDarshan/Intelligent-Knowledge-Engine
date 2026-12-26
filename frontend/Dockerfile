# Build stage: pnpm installs the locked packages and builds the app.
FROM node:26-alpine AS build

# pnpm comes from corepack, pinned by "packageManager" in package.json.
ENV COREPACK_HOME=/opt/corepack
RUN corepack enable

WORKDIR /app

# Install the locked packages first, so code changes do not rebuild this layer.
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .

RUN pnpm build

# Run stage: only Next's standalone server (next.config.js sets output: "standalone").
# No pnpm, npm or Yarn here, so their bundled packages are not in the running image.
FROM node:26-alpine

RUN apk upgrade --no-cache \
    && rm -rf /usr/local/lib/node_modules/npm /usr/local/bin/npm /usr/local/bin/npx \
       /opt/yarn-* /usr/local/bin/yarn /usr/local/bin/yarnpkg

WORKDIR /app
ENV NODE_ENV=production
# Listen on every interface inside the container, not only the container's own hostname.
ENV HOSTNAME=0.0.0.0
ENV PORT=3000

COPY --from=build --chown=node /app/.next/standalone ./
COPY --from=build --chown=node /app/.next/static ./.next/static

# Run as the image's plain node user, not root.
USER node

EXPOSE 3000

CMD ["node", "server.js"]
