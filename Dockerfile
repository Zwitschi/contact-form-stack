# syntax=docker/dockerfile:1.5
FROM python:3.11-slim AS builder
ARG COOLIFY_FQDN
ARG SMTP_PASSWORD
ARG SMTP_SENDER
ARG ADMIN_USERNAME
ARG SMTP_USERNAME
ARG SMTP_RECIPIENTS
ARG SENTRY_DSN
ARG SMTP_USE_TLS
ARG RATE_LIMIT_MAX
ARG GUNICORN_WORKERS
ARG GUNICORN_TIMEOUT
ARG ADMIN_PASSWORD
ARG ENABLE_JSON_LOGS
ARG ENABLE_REQUEST_LOGS
ARG SMTP_PORT
ARG STRICT_ORIGIN_CHECK
ARG ALLOWED_ORIGIN
ARG POSTGRES_USER
ARG POSTGRES_PASSWORD
ARG POSTGRES_DB
ARG POSTGRES_HOST
ARG POSTGRES_PORT
ARG POSTGRES_URL
ARG RATE_LIMIT_WINDOW
ARG RUN_SMTP_INTEGRATION_TEST
ARG DATABASE_URL
ARG REDIS_URL
ARG PYTHON_VERSION
ARG SENTRY_TRACES_SAMPLE_RATE
ARG PYTHON_SHA256
ARG REGISTRY_URL
ARG REGISTRY_USERNAME
ARG REGISTRY_PASSWORD
ARG PATH
ARG LANG
ARG GPG_KEY
ARG FLASK_APP
ARG FLASK_RUN_HOST
ARG PYTHONUNBUFFERED
ARG FLASK_SECRET_KEY
ARG SMTP_HOST
ARG PYTHONPATH

# Optional apt proxy (an estate apt-cacher-ng, or any mirror). Empty by default: a hard-coded
# proxy made the image unbuildable anywhere that cannot reach it, including public CI.
ARG APT_PROXY=

WORKDIR /app

RUN if [ -n "$APT_PROXY" ]; then \
        printf 'Acquire::http::Proxy "%s";\nAcquire::https::Proxy "%s";\n' "$APT_PROXY" "$APT_PROXY" \
            > /etc/apt/apt.conf.d/01proxy; \
    fi

# Install build deps (minimal)
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Copy only what's needed for dependency resolution to leverage cache
COPY requirements.txt ./requirements.txt

# Use BuildKit cache mount for pip wheels/cache to speed up rebuilds when available
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --upgrade pip \
    && python -m pip install --prefix /app/_deps -r requirements.txt

# Copy application source
COPY . /app/src

FROM python:3.11-slim
ARG COOLIFY_FQDN
ARG SMTP_PASSWORD
ARG SMTP_SENDER
ARG ADMIN_USERNAME
ARG SMTP_USERNAME
ARG SMTP_RECIPIENTS
ARG SENTRY_DSN
ARG SMTP_USE_TLS
ARG RATE_LIMIT_MAX
ARG GUNICORN_WORKERS
ARG GUNICORN_TIMEOUT
ARG ADMIN_PASSWORD
ARG ENABLE_JSON_LOGS
ARG ENABLE_REQUEST_LOGS
ARG SMTP_PORT
ARG STRICT_ORIGIN_CHECK
ARG ALLOWED_ORIGIN
ARG POSTGRES_USER
ARG POSTGRES_PASSWORD
ARG POSTGRES_DB
ARG POSTGRES_HOST
ARG POSTGRES_PORT
ARG POSTGRES_URL
ARG RATE_LIMIT_WINDOW
ARG RUN_SMTP_INTEGRATION_TEST
ARG DATABASE_URL
ARG REDIS_URL
ARG PYTHON_VERSION
ARG SENTRY_TRACES_SAMPLE_RATE
ARG PYTHON_SHA256
ARG REGISTRY_URL
ARG REGISTRY_USERNAME
ARG REGISTRY_PASSWORD
ARG PATH
ARG LANG
ARG GPG_KEY
ARG FLASK_APP
ARG FLASK_RUN_HOST
ARG PYTHONUNBUFFERED
ARG FLASK_SECRET_KEY
ARG SMTP_HOST
ARG PYTHONPATH

ARG APT_PROXY=

WORKDIR /app

# Same proxy setting as the builder stage, and the same default of "none".
RUN if [ -n "$APT_PROXY" ]; then \
        printf 'Acquire::http::Proxy "%s";\nAcquire::https::Proxy "%s";\n' "$APT_PROXY" "$APT_PROXY" \
            > /etc/apt/apt.conf.d/01proxy; \
    fi

# Create non-root user
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser

# Copy installed deps from builder
COPY --from=builder /app/_deps /app/_deps
ENV PYTHONPATH=/app/_deps/lib/python3.11/site-packages:/app
ENV PATH=/app/_deps/bin:$PATH

# Copy application code and entrypoint
COPY --from=builder /app/src /app
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# Install only runtime packages required (curl for healthcheck). keep packages minimal.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /app/data \
    && chown -R appuser:appgroup /app/data

USER appuser

ENV FLASK_APP=app.py
ENV FLASK_RUN_HOST=0.0.0.0
ENV PYTHONUNBUFFERED=1
ENV GUNICORN_WORKERS=2
ENV GUNICORN_TIMEOUT=30

EXPOSE 5002

# Docker HEALTHCHECK: check the /health endpoint
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -f http://localhost:5002/health || exit 1

# Default to the entrypoint script which computes worker count if not provided
ENTRYPOINT ["/app/entrypoint.sh"]