# Dev image for the FastAPI service (single-stage, dev only; see docs/foundations.md §5).
FROM python:3.14-slim

ARG HOST_UID=1000
ARG HOST_GID=1000

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /uvx /usr/local/bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid "${HOST_GID}" app \
    && useradd --uid "${HOST_UID}" --gid "${HOST_GID}" --create-home --shell /bin/bash app \
    && git config --system --add safe.directory /app \
    && mkdir -p /opt/venv /app /home/app/.cache/uv \
    && chown -R app:app /opt/venv /app /home/app/.cache

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON_PREFERENCE=only-system \
    UV_CACHE_DIR=/home/app/.cache/uv \
    UV_LINK_MODE=copy \
    RUFF_CACHE_DIR=/home/app/.cache/ruff \
    MYPY_CACHE_DIR=/home/app/.cache/mypy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PATH=/opt/venv/bin:$PATH

USER app
WORKDIR /app

COPY --chown=app:app apps/api/pyproject.toml apps/api/uv.lock ./
RUN uv sync --frozen --no-install-project

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
    CMD curl -fsS http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "bibuilder.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "/app/src"]
