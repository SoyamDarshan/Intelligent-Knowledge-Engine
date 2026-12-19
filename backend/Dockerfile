FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /usr/local/bin/uv

WORKDIR /app

# Outside /app: docker-compose mounts ./backend over /app, which would hide a venv there.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv

# Install the locked packages first, so code changes do not rebuild this layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .

# Run as a plain user, not root; it owns the venv so uv can use it.
RUN useradd --create-home --uid 1000 app && chown -R app /opt/venv
USER app

CMD ["uv", "run", "--frozen", "--no-dev", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
