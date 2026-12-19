FROM node:24-alpine

# pnpm comes from corepack, pinned by "packageManager" in package.json.
RUN corepack enable

WORKDIR /app

# Install the locked packages first, so code changes do not rebuild this layer.
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .

RUN pnpm build

CMD ["pnpm", "start"]
