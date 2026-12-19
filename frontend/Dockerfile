FROM node:24-alpine

# pnpm comes from corepack, pinned by "packageManager" in package.json. A shared corepack
# folder keeps the pnpm downloaded at build time usable by the non-root user below.
ENV COREPACK_HOME=/opt/corepack
RUN corepack enable && mkdir -p /opt/corepack && chmod 755 /opt/corepack

WORKDIR /app

# Install the locked packages first, so code changes do not rebuild this layer.
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .

RUN pnpm build

# Run as the image's plain node user, not root.
USER node

CMD ["pnpm", "start"]
