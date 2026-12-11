# Dev image for the React + Vite SPA (single-stage, dev only; see docs/foundations.md §5).
FROM node:26-slim

ARG HOST_UID=1000
ARG HOST_GID=1000

# The base image ships a "node" user with UID/GID 1000; replace it with "app" built from the host IDs.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl \
    && rm -rf /var/lib/apt/lists/* \
    && userdel --remove node \
    && groupadd --gid "${HOST_GID}" app \
    && useradd --uid "${HOST_UID}" --gid "${HOST_GID}" --create-home --shell /bin/bash app \
    && git config --system --add safe.directory /app \
    && mkdir -p /app/node_modules /home/app/.npm \
    && chown -R app:app /app /home/app/.npm

COPY --chmod=755 infra/docker/web/entrypoint.sh /usr/local/bin/web-entrypoint

ENV npm_config_cache=/home/app/.npm \
    npm_config_update_notifier=false \
    npm_config_fund=false

USER app
WORKDIR /app

EXPOSE 5173
HEALTHCHECK --interval=10s --timeout=3s --start-period=120s --retries=5 \
    CMD curl -fsS http://localhost:5173/ || exit 1

ENTRYPOINT ["web-entrypoint"]
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173", "--strictPort"]
