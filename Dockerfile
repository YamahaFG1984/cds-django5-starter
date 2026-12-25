# syntax=docker/dockerfile:1.7
# =============================================================================
# CDS Django 5.2 Starter — Production Multi-Stage Dockerfile
# Stage 1: Build Tailwind CSS v4 + DaisyUI v5 & sync vendored HTMX/Alpine
# Stage 2: Install locked Python 3.12 production dependencies via uv
# Stage 3: Minimal non-root Python runtime (zero Node.js, WhiteNoise + Gunicorn)
# =============================================================================

FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/src ./src
COPY templates /build/templates
COPY apps /build/apps
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS python-builder
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=config.settings.production

RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app

COPY --from=python-builder --chown=appuser:appuser /app/.venv /app/.venv
COPY --chown=appuser:appuser manage.py ./
COPY --chown=appuser:appuser config ./config
COPY --chown=appuser:appuser apps ./apps
COPY --chown=appuser:appuser templates ./templates
COPY --chown=appuser:appuser static ./static
COPY --from=frontend-builder --chown=appuser:appuser /build/static/css/app.css ./static/css/app.css
COPY --from=frontend-builder --chown=appuser:appuser /build/static/vendor ./static/vendor

RUN mkdir -p /app/staticfiles /app/media \
    && chown -R appuser:appuser /app/staticfiles /app/media

USER appuser

# Pre-collect compressed & hashed static assets (WhiteNoise Manifest storage)
RUN DJANGO_SECRET_KEY="build-time-placeholder-secret-key-not-used-at-runtime" \
    DJANGO_ALLOWED_HOSTS="localhost" \
    python manage.py collectstatic --noinput

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; r = urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3); assert r.status == 200"

CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "60", "--forwarded-allow-ips", "*", "--access-logfile", "-", "--error-logfile", "-"]
