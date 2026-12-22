---
status: approved             # draft | approved   (refers to the core: Part A + Part C)
mode: greenfield           # greenfield | adopted
last_updated: 2026-12-21
---

# Foundations: ai-sql-bi-builder

> The project's engineering principles.
> - **Core** (Part A + Part C) is decided **before the PRD**: language, framework, repo tree, Docker, network and conventions. It does not depend on the product.
> - **Capabilities** (Part B) are decided **after the PRD, one milestone at a time**, with `/plan-foundations --capabilities <milestone>`.
>
> `/plan-prd`, `/plan-dev` and `/implement` read this file and must not contradict it. Only `/plan-foundations` writes it.
>
> Status tags used below:
> - **[LOCKED]**: decided or approved by the owner. Immutable. Changing it requires the owner to say so explicitly.
> - **[PROPOSED]**: suggested by Claude, not yet approved.
> - **[OPEN]**: unresolved. Commands must ask, never assume.
> - **[OBSERVED]**: found in an existing codebase (adopt mode). It becomes [LOCKED] once the owner confirms it.

## 0. Locked decisions (summary)

One line per locked decision. This is the first thing every command reads.

| # | Decision | Value | Part |
|---|----------|-------|------|
| 1 | Context | Personal project | A |
| 2 | System shape | SPA + JSON API, same origin behind one proxy | A |
| 3 | Backend language | Python 3.14 | A |
| 4 | Backend framework | FastAPI | A |
| 5 | Frontend | React + Vite + TypeScript SPA (client-rendered) | A |
| 6 | App database | PostgreSQL 18 | A |
| 7 | ORM / migrations | SQLAlchemy 2 (async) + Alembic | A |
| 8 | Repo layout | `apps/api` + `apps/web` side by side, `infra/` at root | A |
| 9 | Everything runs in containers | No host runtime (Python, uv, Node, npm, psql) is used; Docker is the only prerequisite | A |
| 10 | Dockerfiles | Dev: single-stage, one per app. Prod: separate multi-stage `Dockerfile.prod` files (§5.3) | A |
| 11 | Compose skeleton | `proxy` (nginx) + `api` + `web` + `db` | A |
| 12 | Network | Only `proxy` published, on `127.0.0.1:8080`; `/api/*` → api, `/` → web; CORS off | A |
| 13 | Container rules | Template defaults in §5.2 and §6.2 kept | A |
| 14 | Entry point | `bin/dev` wrapper | A |
| 15 | Deploy target | One OCI VM (Oracle Linux, arm64) with Docker Compose (§6.4) | A |
| 16 | Python tooling | ruff (lint + format), mypy `--strict`, pytest, import-linter | C |
| 17 | Web tooling | ESLint (typescript-eslint, react-hooks) + Prettier, `tsc --noEmit`, Vitest + Testing Library | C |
| 18 | Git | Conventional Commits, short-lived branches merged to `main` by PR | C |
| 19 | CI | GitHub Actions (`.github/workflows/ci.yml`) on every PR and push to `main`: `bin/dev` lint, typecheck, test, e2e; no secrets | C |
| 20 | Non-goals | No microservices, no Kubernetes, no SSR/Next.js, no write SQL on user databases | C |
| 21 | Web runtime / package manager | Node.js 26 LTS, npm | A |
| 22 | DB driver | psycopg 3 (async app + sync Alembic) | A |
| 23 | API routing | All routes under `/api`, unversioned; streaming same-origin under `/api` | A |
| 24 | LLM (M1) | Own provider interface; Groq (`groq`, `openai/gpt-oss-120b`) default, Gemini (`google-genai`, `gemini-3.5-flash-lite`) fallback; no LiteLLM | B |
| 25 | LLM data rule | Free-tier keys only with sample-data connections; client schemas need a paid tier | B |
| 26 | Charting (M1) | Apache ECharts 6; the model returns a fixed chart spec, our code builds the ECharts option | B |
| 27 | UI kit (M1) | shadcn/ui + Tailwind CSS 4; TanStack Table for results | B |
| 28 | User DB connections (M1) | psycopg 3 read-only transactions + timeout + row cap; passwords encrypted with `cryptography` Fernet | B |
| 29 | SQL guard (M1) | sqlglot: one SELECT only, deny-list, LIMIT injected | B |
| 30 | Sample data (M1) | `sampledb` service (`postgres:18`), seeded from `infra/sampledb/`, read-only `sample_reader` role | B |
| 31 | Web routing / data (M1) | React Router 8 (SPA mode), TanStack Query 5; ECharts via own hook | B |
| 32 | Dashboard grid (M2) | react-grid-layout 2.x; stored layout is plain `{i, x, y, w, h}` | B |
| 33 | Date-range picker (M2) | shadcn Calendar (range) + Popover, with react-day-picker 10 and date-fns 4 | B |
| 34 | Date filter (M2) | sqlglot injects the range into the `WHERE` of the saved SQL; guard reruns after the rewrite | B |
| 35 | End-to-end tests | Playwright 1.66.x in a root `e2e/` npm project; `bin/dev e2e` runs it in its own compose project (`compose.e2e.yaml`) | C |
| 36 | Fake LLM provider | `LLM_PROVIDER=fake`, allowed only when `APP_ENV` is `local`, `test` or `ci`; used by e2e and CI, never calls out | B |
| 37 | CI sample data | Committed synthetic `infra/sampledb/fixtures/sampledb.fixture.csv`, loaded only when `sampledb.csv` is missing | B |
| 38 | Password hashing (M3) | argon2-cffi 25.x, Argon2id; only `modules/accounts` imports it | B |
| 39 | Sessions and roles (M3) | Own code: server-side sessions (token SHA-256 in the app db, §7.1 cookie), roles viewer/builder/admin checked in the api, signed in by default, Origin check on writes | B |
| 40 | First admin | `bin/dev create-admin` creates the first admin; refuses when one exists | A |
| 41 | Runtime settings (M4) | Own code in `modules/settings`: LLM settings, keys and query limits read from the app db first, then `.env`, then default; admin-only routes; version counter checked per request | B |
| 42 | Encryption keys (M4) | `ENCRYPTION_KEYS` (MultiFernet, first key encrypts) for connection passwords and secret settings; `rotate-keys` CLI; `CONNECTION_ENCRYPTION_KEY` read while set | B |
| 43 | Production HTTPS | nginx only, with its bundled ACME module (Let's Encrypt); no second proxy | A |
| 44 | Production images | Built for arm64 by GitHub Actions, stored on GHCR (public); the server only pulls | A |
| 45 | Backups | Nightly dump of the app database to a private OCI Object Storage bucket | A |

---

# PART A: Core (mandatory, decided before the PRD)

## 1. Overview and system shape

- **Project:** ai-sql-bi-builder. Ask questions about data in natural language and get SQL, charts and dashboards. [LOCKED]
- **Context:** personal. [LOCKED]
- **System type:** SPA + API. A React SPA talks to a FastAPI JSON API; both are served from one origin through an nginx proxy. [LOCKED]
- **Clients that talk to the system:** the browser SPA only. Third-party clients are not planned (decided per milestone if they appear). [LOCKED]
- **Environments:** local and production. No staging. [LOCKED]
- **Target deploy:** one OCI VM (`VM.Standard.A1.Flex`, arm64, 1 OCPU, 6 GB RAM, 100 GB disk, Oracle Linux) running Docker Compose. [LOCKED] Images and config stay portable (plain Docker, env-driven config, no host assumptions). [LOCKED]

## 2. Language and runtime

| Item | Value | Status |
|------|-------|--------|
| Language | Python (api), TypeScript (web) | [LOCKED] |
| Language version | Python **3.14** (latest 3.14.x patch via the `python:3.14-slim` image). Python 3.15 is a later foundations change. | [LOCKED] |
| Required extensions / system libs | None beyond the slim image for F000. `libpq` is not needed (psycopg binary wheel). Capabilities add their own (Part B). | [LOCKED] |
| Package manager(s) | **uv 0.13.x** for Python (binary copied from `ghcr.io/astral-sh/uv:0.13`, `uv.lock` committed); **npm** (bundled with Node) for web, `package-lock.json` committed | [LOCKED] |
| Runtime for frontend build | **Node.js 26 LTS** (`node:26-slim`); Active LTS since 2026-10-28, supported to 2029-04 | [LOCKED] |

Rule: **no host toolchain.** Every runtime and tool (Python, uv, Node, npm, linters, test runners, `psql`) is installed by a Dockerfile or pulled as an image. Commands are run through `bin/dev`, never directly on the host. uv must use the image's Python (`UV_PYTHON_DOWNLOADS=never`, `UV_PYTHON_PREFERENCE=only-system`). [LOCKED]

## 3. Framework

| Item | Value | Status |
|------|-------|--------|
| Framework | FastAPI (api), React (web) | [LOCKED] |
| Version | FastAPI **0.163.x** (supports Python 3.14 and 3.15); React **19.3.x**; Vite **8.x** with `@vitejs/plugin-react` 6.x | [LOCKED] |
| Starter kit / skeleton | None. api is a hand-rolled uv project with an `src/` layout; web starts from `npm create vite` `react-ts` template | [LOCKED] |
| Architecture style | Modular monolith. `apps/api/src/bibuilder/modules/<domain>/` per domain (router, schemas, service, models, repository). Cross-module access only through a module's public `__init__` API; enforced by import-linter contracts | [LOCKED] |
| Frontend approach | Client-rendered React SPA (TypeScript), served by the Vite dev server in dev | [LOCKED] |

## 4. Repository structure

**Layout type:** backend + frontend side by side under `apps/`. [LOCKED]

```text
ai-sql-bi-builder/
├── apps/
│   ├── api/                      # FastAPI, uv project
│   │   ├── pyproject.toml        # deps + ruff, mypy, pytest, import-linter config
│   │   ├── uv.lock
│   │   ├── alembic.ini
│   │   ├── src/bibuilder/
│   │   │   ├── main.py           # app factory, router mounting under /api
│   │   │   ├── core/             # settings, db engine/session, logging
│   │   │   └── modules/          # one package per domain (e.g. health/)
│   │   ├── migrations/           # Alembic env + versions
│   │   └── tests/                # mirrors src/ (unit/, api/)
│   └── web/                      # React + Vite + TS
│       ├── package.json
│       ├── package-lock.json
│       ├── vite.config.ts
│       ├── tsconfig*.json
│       ├── eslint.config.js
│       ├── index.html
│       └── src/
│           ├── main.tsx
│           ├── app/              # shell, routing, providers
│           ├── features/         # one folder per feature
│           └── shared/           # api client, ui primitives, utils
├── infra/
│   ├── docker/
│   │   ├── api/Dockerfile        # dev; Dockerfile.prod next to it (§5.3)
│   │   ├── web/Dockerfile        # dev
│   │   └── proxy/Dockerfile.prod # nginx + built SPA (§5.3)
│   └── nginx/                    # default.conf (dev), prod config template
├── e2e/                          # Playwright end-to-end tests (own npm project, §10)
│   ├── package.json
│   ├── package-lock.json
│   ├── playwright.config.ts
│   └── tests/                    # one *.spec.ts per user journey
├── .github/workflows/            # ci.yml (§10), release.yml (§6.4)
├── bin/dev                       # single entry point (§6.3)
├── bin/prod                      # production entry point, run on the server (§6.4)
├── compose.yaml
├── compose.override.yaml         # dev-only bits (bind mounts, reload, db port)
├── compose.e2e.yaml              # e2e stack overrides + Playwright runner (§10)
├── compose.prod.yaml             # production stack, used alone (§6.4)
├── docs/                         # foundations, architecture
├── specs/                        # product and feature specs
├── .env.example
├── .env.prod.example             # production variables (§9)
├── .editorconfig
├── .gitignore
├── LICENSE
└── README.md
```

**Rules**
- Application code: `apps/api/src/bibuilder/` and `apps/web/src/` only. [LOCKED]
- Infra files: `infra/` (Dockerfiles, nginx). Compose files and `bin/dev` at the repo root. [LOCKED]
- Docs: `docs/` for foundations and architecture; `specs/` for product and feature specs. [LOCKED]
- Tests: api in `apps/api/tests/` (mirrors `src/`); web co-located as `*.test.ts(x)` next to the code, with shared setup in `apps/web/src/test/`. [LOCKED] End-to-end tests in the root `e2e/` project, one `*.spec.ts` per user journey; they import nothing from `apps/`. [LOCKED]
- Naming: Python package `bibuilder`, `snake_case` modules; web folders `kebab-case`, React components `PascalCase.tsx`, hooks `useX.ts`. [LOCKED]
- Never committed: `.env`, `.venv/`, `node_modules/`, `dist/`, caches (`.ruff_cache`, `.mypy_cache`, `.pytest_cache`), coverage output, any credentials. [LOCKED]

## 5. Dockerfile

### 5.1 Skeleton

| Item | Value | Status |
|------|-------|--------|
| Number of Dockerfiles / location | Two: `infra/docker/api/Dockerfile`, `infra/docker/web/Dockerfile`. Proxy and db use official images, no Dockerfile | [LOCKED] |
| Base image (with tag) | api: `python:3.14-slim` (Debian); web: `node:26-slim`; proxy: `nginx:<stable>-alpine` (stable tag pinned at F000); db: `postgres:18` | [LOCKED] |
| Multi-stage? Stages | **Single-stage** | [LOCKED] |
| Targets | **Dev only.** Production images have their own files (§5.3) | [LOCKED] |
| System packages / extensions installed | api: `git`, `curl` (healthcheck), uv binary via `COPY --from=ghcr.io/astral-sh/uv:0.13`; web: `git`, `curl` | [LOCKED] |
| Dependency install strategy | api: `uv sync --frozen` into `/opt/venv` (`UV_PROJECT_ENVIRONMENT=/opt/venv`, outside the bind mount), dev group included. web: `npm ci` into a named volume mounted at `apps/web/node_modules`, run by `bin/dev up` when the volume is empty or the lockfile changed | [LOCKED] |
| Process manager / entrypoint | api: `uvicorn bibuilder.main:app --host 0.0.0.0 --port 8000 --reload`; web: `npm run dev -- --host 0.0.0.0 --port 5173` | [LOCKED] |
| Healthcheck | api: `curl -fsS http://localhost:8000/api/health`; web: `curl -fsS http://localhost:5173/`; db: `pg_isready`; proxy: `wget -qO- http://localhost/healthz` | [LOCKED] |

### 5.2 Rules

- Run as a non-root user built from `HOST_UID` / `HOST_GID` build args (`id -u` / `id -g`), so files created in bind mounts belong to the host user. [LOCKED]
- Pin package-manager versions where practical (uv image tag, Node major). Prefer official or well-maintained base images. [LOCKED]
- Keep package-manager and tool caches outside the repository (named volume or home dir in the image): uv cache in `/home/app/.cache/uv`, npm cache in `/home/app/.npm`, venv in `/opt/venv`, `node_modules` in a named volume. [LOCKED]
- Set `git safe.directory` narrowly, to the workspace path only, when needed. [LOCKED]
- Never bake secrets into images. Use build secrets or runtime env. [LOCKED]
- Nothing is installed or downloaded on the host; a tool needed by the project goes into a Dockerfile (or a pinned image) first. [LOCKED]
- A capability that needs extra extensions or packages adds them to the Dockerfile that needs them and records this in its Part B "Impacts: Dockerfile" row. [LOCKED]

### 5.3 Production images

| Item | Value | Status |
|------|-------|--------|
| Files | `infra/docker/api/Dockerfile.prod` and `infra/docker/proxy/Dockerfile.prod`. The dev Dockerfiles do not change | [LOCKED] |
| api | Multi-stage on `python:3.14-slim`: `uv sync --frozen --no-dev`, then code and migrations copied into a clean stage without uv or git. One uvicorn process, no `--reload`, fixed non-root user | [LOCKED] |
| proxy | Stage 1 `node:26-slim` runs `npm ci` and `vite build`; stage 2 is the pinned `nginx:<stable>-alpine` with the built files and the production config. No Node or `web` service runs in production | [LOCKED] |
| Build and registry | GitHub Actions on an arm64 runner, pushed to `ghcr.io`, public | [LOCKED] |
| Tags | Full commit SHA; the server always runs an exact SHA, never `latest` | [LOCKED] |

The §5.2 rules apply, except the `HOST_UID` / `HOST_GID` rule: production has no source bind mounts. [LOCKED]

## 6. docker-compose

**Files:** `compose.yaml` (services, networks, volumes, healthchecks) and `compose.override.yaml` (dev: bind mounts, reload commands, optional db port). `compose.prod.yaml` is the production stack (§6.4). [LOCKED]

### 6.1 Skeleton (only what F000 needs to boot)

| Service | Image / build | Purpose | Ports (host:container) | Depends on | Volumes | Status |
|---------|---------------|---------|------------------------|------------|---------|--------|
| proxy | `nginx:<stable>-alpine` + `infra/nginx/default.conf` | Single entry point; routes `/api/*` → api, `/` → web (incl. Vite HMR websocket) | `127.0.0.1:8080:80` | api, web (healthy) | config bind mount (ro) | [LOCKED] |
| api | build `infra/docker/api` | FastAPI on uvicorn `--reload` | none | db (healthy) | `./apps/api` bind mount; `uv_cache` | [LOCKED] |
| web | build `infra/docker/web` | Vite dev server with HMR | none | none | `./apps/web` bind mount; `web_node_modules`; `npm_cache` | [LOCKED] |
| db | `postgres:18` | App database | `127.0.0.1:5432:5432` (override only, for DB tools) | none | `db_data` | [LOCKED] |

### 6.2 Rules for adding a service

Capabilities add services by following these rules. They record the service in their Part B block and do **not** edit the skeleton table.

- Service naming: short lowercase role name (`worker`, `redis`, `mailpit`), no project prefix (compose adds it). [LOCKED]
- Networks: a single `internal` network for all services; only `proxy` publishes a port. A new public-facing service is routed through `proxy`, never published. [LOCKED]
- Development ports are published on `127.0.0.1` only, never `0.0.0.0`. [LOCKED]
- Every service that others depend on has a healthcheck; `depends_on` uses `condition: service_healthy`. [LOCKED]
- Persistent data uses named volumes; source code uses bind mounts. [LOCKED]
- Env vars: one root `.env` (gitignored) loaded via `env_file`; `.env.example` with placeholders is committed and lists every variable with a comment. Settings are read in the api only through `pydantic-settings` in `core/`. [LOCKED]
- Dev-only vs prod-only services: dev-only tooling (e.g. a mail catcher) goes in `compose.override.yaml`; prod-only services go in `compose.prod.yaml`. [LOCKED]

### 6.3 Single entry point

- Wrapper: `bin/dev` (bash). [LOCKED]
- Interface: `bin/dev up | down | logs [svc] | sh <svc> | test [api|web] | lint [api|web] | fmt [api|web] | typecheck [api|web] | migrate [alembic args] | psql | uv <args> | npm <args>`. Each command runs inside the right container. [LOCKED]
- `bin/dev create-admin` asks for email, name and password (no echo) and creates the first admin in the api container; it refuses when an admin exists. `bin/dev e2e` and `bin/dev ci-env` create a throwaway admin for their own stacks. [LOCKED]
- The wrapper must not hide destructive behaviour: volume removal and db reset need an explicit `bin/dev reset-db` (with confirmation). `down` never removes volumes. [LOCKED]
- The wrapper exports `HOST_UID`/`HOST_GID` from `id -u`/`id -g` for builds. [LOCKED]
- `bin/dev e2e [playwright args]` starts a separate compose project (`ai-sql-bi-builder-e2e`: `compose.yaml` + `compose.override.yaml` + `compose.e2e.yaml`) with its own volumes, proxy on `127.0.0.1:${E2E_PORT:-8081}`, `APP_ENV=test` and `LLM_PROVIDER=fake`; runs Playwright in the `e2e` service; then removes that project's containers and volumes (they belong to the throwaway e2e project only, never the dev stack). It exits with Playwright's code. [LOCKED]

### 6.4 Production

- **File:** `compose.prod.yaml` is complete and used alone, never merged with `compose.yaml`, so no dev port, bind mount or reload command can reach production. Project name `ai-sql-bi-builder-prod`. [LOCKED]
- **Services:** `proxy`, `api`, `db` and `sampledb` (demo data), all with healthchecks, `restart: unless-stopped` and rotated logs. [LOCKED]
- **Release:** `.github/workflows/release.yml` builds and pushes the images after CI passes on `main`, using only the built-in `GITHUB_TOKEN` (`packages: write`). CI itself keeps `contents: read`. [LOCKED]
- **Deploy:** started by the owner on the server, never automatic. The server needs only Docker, git and bash. [LOCKED]
- **Wrapper:** `bin/prod deploy [sha] | status | logs [svc] | create-admin | backup | restore <file>`. `deploy` takes a backup, pulls the images, runs migrations, starts the stack and waits until it is healthy. [LOCKED]
- **Rollback:** `bin/prod deploy <older sha>`. Migrations are not reversed; if the older version cannot use the newer schema, restore the backup taken by that deploy. [LOCKED]
- **Backups:** nightly `pg_dump` of the app database to a private OCI Object Storage bucket. [LOCKED] A systemd timer runs `bin/prod backup`; the upload uses a write-only pre-authenticated URL kept in `.env`, so no OCI API key is on the server. The last 7 dumps also stay on the server; the bucket keeps 30 days. `sampledb` is not backed up. [LOCKED]
- **Restore:** `restore` asks for confirmation. A restore is tested once before the first real use. [LOCKED]

## 7. Network architecture

### 7.1 Skeleton

- **Compose networks:** one internal network (`internal`). [LOCKED]
- **Entry point:** nginx (`proxy`). [LOCKED]
- **Public routes:** `/api/*` → `api:8000` (FastAPI mounts its routers under `/api`, no prefix stripping); `/` and everything else → `web:5173`, including the Vite HMR websocket (`Upgrade` headers forwarded). `/healthz` answered by nginx itself. [LOCKED]
- **Ports exposed to host:** `127.0.0.1:8080` (proxy). Optional `127.0.0.1:5432` (db) in the dev override. [LOCKED]
- **Service-to-service communication:** HTTP over compose DNS names (`api`, `web`); api → db at `db:5432` with `postgresql+psycopg://`. [LOCKED]
- **TLS / domains:** none locally (`http://localhost:8080`). Production: §7.3. [LOCKED]
- **CORS / cookie / session rules:** same origin, so CORS is **off**. Any session cookie is `HttpOnly`, `SameSite=Lax`, host-only (no `Domain`), `Secure` outside local. The SPA calls relative `/api/...` URLs only. [LOCKED]

```text
browser ──http://localhost:8080──▶ proxy (nginx)
                                     ├── /api/*  ──▶ api:8000 (FastAPI) ──▶ db:5432 (Postgres 18)
                                     └── /*      ──▶ web:5173 (Vite dev + HMR ws)
```

### 7.2 Rules for adding a route or port

- New public routes go through the entry point; services are never exposed directly. [LOCKED]
- Websocket or other long-lived connections (e.g. streaming LLM output): same origin, under `/api/...` (SSE or websocket), with nginx buffering off for that location. No subdomains. [LOCKED]
- All API routes live under `/api`; versioning (`/api/v1`) is decided only if a non-SPA client appears. [LOCKED]
- A capability that adds a route or port records it in its Part B "Impacts: network" row. [LOCKED]

### 7.3 Production

- **Entry point:** nginx ends TLS itself, with a Let's Encrypt certificate obtained and renewed by its bundled `ngx_http_acme_module` (HTTP-01 on port 80). [LOCKED] Certificates and the account key live in a named volume. [LOCKED]
- **Domain:** a DuckDNS subdomain, set with `APP_DOMAIN`. [LOCKED]
- **Published ports:** only `proxy`, on `80` (certificate check and redirect to HTTPS) and `443`. `api`, `db` and `sampledb` publish nothing. SSH is key-only. [LOCKED]
- **Routes:** `/api/*` → `api:8000`; everything else → the built SPA, falling back to `index.html`. [LOCKED]
- **Hardening:** HSTS and basic security headers; a per-IP request limit on `/api/auth/login`, on top of the per-account lockout; requests for any other host name are refused. [LOCKED]

## 8. Core dependencies

| Dependency | Version | Role | Status |
|------------|---------|------|--------|
| FastAPI | 0.163.x | HTTP API framework | [LOCKED] |
| uvicorn[standard] | latest at F000 | ASGI server (dev `--reload`) | [LOCKED] |
| Pydantic / pydantic-settings | 2.x | Schemas, typed settings from env | [LOCKED] |
| SQLAlchemy | 2.x (asyncio) | ORM for the app database | [LOCKED] |
| Alembic | 1.x | Migrations | [LOCKED] |
| psycopg[binary] | 3.x | Postgres driver (async for the app, sync for Alembic), one driver for both | [LOCKED] |
| React / react-dom | 19.3.x | UI | [LOCKED] |
| Vite + @vitejs/plugin-react | 8.x / 6.x | Dev server and build | [LOCKED] |
| TypeScript | latest stable at F000 | Typing | [LOCKED] |

Routing, data fetching, UI kit and charting on the web side are capabilities (Part B), not core.

---

# PART B: Capabilities (decided per milestone, after the PRD)

Filled by `/plan-foundations --capabilities <milestone>`. **An empty Part B when the core is approved is normal.**

Each capability is one block and follows the rules in §5.2, §6.2 and §7.2. If the owner named a library, it is **[LOCKED]**. If not, Claude proposes a default plus alternatives.

Expected for this product (decided per milestone, not now): LLM provider and SDK, connections to user databases, SQL parsing and validation, charting, auth, background jobs.

M1 source (`specs/product.md`): *"A user connects a read-only Postgres database, asks a question in plain language, and sees the SQL, a result table and a chart."* Auth, saved templates, streaming and vector search are not M1 and are not decided here.

### Capability: LLM provider and SDK

| Item | Value |
|------|-------|
| Needed by | M1 ("asks a question in plain language") |
| Library / service | Own `LLMProvider` interface in `modules/llm/` with one adapter per provider: **Google Gemini** via the official `google-genai` SDK, **Groq** via the official `groq` SDK. Default provider Groq with `openai/gpt-oss-120b`; fallback Gemini with `gemini-3.5-flash-lite` when the default fails on quota or availability. |
| Version | `google-genai` latest 3.x at implementation (v3.0 switched the default API version to `v1`); `groq` latest 1.x (v1.7.0 seen in Groq's changelog). Both pinned exactly in `uv.lock`. Python 3.14 support is not stated by either project: confirm at `bin/dev uv add`; a failure is a change request. |
| Why this one | Owner has free API access to both. Own adapter keeps the api provider-agnostic (Claude or OpenAI adapters can be added the same way later) without a third-party routing layer. |
| Alternatives considered | LiteLLM (rejected: PyPI releases 1.82.7/1.82.8 in March 2026 and 1.107.0 in October 2026 were hijacked to steal credentials; this app holds LLM keys and DB credentials). Anthropic `anthropic` SDK with Claude (not chosen for M1; possible later adapter). |
| Status | [LOCKED] (owner choice) |
| Impacts: Dockerfile | None (pure Python wheels). |
| Impacts: compose | None. api reaches the providers over outbound HTTPS. |
| Impacts: network | No new route or port. M1 returns the answer in one JSON response; streaming under `/api` (§7.2) is not part of M1. |
| Impacts: repo tree | `apps/api/src/bibuilder/modules/llm/` (interface, `gemini.py`, `groq.py` adapters, prompt templates). A third adapter, `_fake.py`, for e2e and CI (see "Fake provider" below). [LOCKED] |
| Fake provider | `LLM_PROVIDER=fake` selects an in-process `FakeProvider` that implements `LLMProvider`, makes no network call and needs no key. It answers a small fixed table of questions (matched after trimming and lowercasing) with valid structured output (SQL over `supply_chain_products` + chart spec + explanation) that passes the same Pydantic schema and SQL guard as real answers; any other question gets an `InvalidAnswer` error, so tests never pass on a made-up answer. With `fake`, no fallback is built. Settings refuse `fake` (startup error) unless `APP_ENV` is `local`, `test` or `ci`. The fake is covered by unit tests (answers, unknown question, settings guard) and an api test through `/api` with `LLM_PROVIDER=fake`. The free-tier data rule (constraint 3) is unchanged. [LOCKED] |
| Config / env vars | `LLM_PROVIDER=groq` (`groq`, `gemini`, or `fake` outside prod, see above), `LLM_FALLBACK_PROVIDER=gemini` (empty disables fallback), `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-120b`, `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `LLM_TIER=free` (`free` or `paid`). Keys only in `.env`; `.env.example` holds placeholders. **M4 change [LOCKED]:** these values are read from the admin-managed settings in the app database first, with `.env` as fallback; keys are stored there encrypted (see "Runtime settings" and "Encryption key list" below). |
| Constraints | (1) Other modules call only the `LLMProvider` interface, never an SDK directly (import-linter contract). (2) The model returns structured output (SQL + chart spec + short explanation) validated against a Pydantic schema; invalid output is an error shown to the user, never executed. (3) **Free tiers for sample data only:** Gemini's free tier lets Google use prompts and responses for product improvement, with human review. While `LLM_TIER=free`, the api refuses to send the schema or question of any connection not marked as sample data. Client schemas need `LLM_TIER=paid` with a paid key. (4) Keys and prompts containing schema are never logged. (5) Free-tier rate limits are per model and change often; a quota error triggers the fallback once, then surfaces as a clear error. (6) Groq's free limits for `openai/gpt-oss-120b` (checked 2026-12-13) are 30 requests/min, 1,000/day, 8K tokens/min and 200K tokens/day, so prompts send a compact schema. (7) Groq strict structured output needs every field `required` and `additionalProperties: false`, and excludes streaming and tool use. |

### Capability: User database connections (read-only Postgres)

| Item | Value |
|------|-------|
| Needed by | M1 ("connects a read-only Postgres database") |
| Library / service | Existing core driver **psycopg 3** (async), a separate connection per user database (not the SQLAlchemy app engine). Stored passwords encrypted with **`cryptography`** Fernet. |
| Version | psycopg 3.x (core §8); `cryptography` >= 50.0.0 (50.0.2 latest seen; versions below 50.0.0 have CVE-2026-69247). |
| Why this one | No new driver: reuses the locked one. Fernet is a vetted, simple authenticated encryption for secrets at rest in the app database. |
| Alternatives considered | One connection defined only in `.env` for M1 (simpler, but users could not add a database from the UI as M1 describes); storing passwords in plain text (rejected). |
| Status | [LOCKED] |
| Impacts: Dockerfile | None (`cryptography` and psycopg ship binary wheels). |
| Impacts: compose | None for the capability itself (see the sample database block). |
| Impacts: network | api connects outbound to user databases on their host and port. New routes under `/api` only (e.g. `/api/connections`). |
| Impacts: repo tree | `apps/api/src/bibuilder/modules/connections/` (model, encrypted credential field, introspection of schema, read-only executor). Alembic migration for the connections table. |
| Config / env vars | `CONNECTION_ENCRYPTION_KEY` (Fernet key, generated once per environment, documented in `.env.example` with the generate command run through `bin/dev`), `QUERY_TIMEOUT_MS` (default 15000), `QUERY_ROW_LIMIT` (default 1000). **M4 change [LOCKED]:** `CONNECTION_ENCRYPTION_KEY` is replaced by `ENCRYPTION_KEYS` (still read while set), and the two limits move to the admin-managed settings with `.env` as fallback (see the M4 blocks below). |
| Constraints | (1) Every user query runs in a `READ ONLY` transaction with `statement_timeout` set, and only after the SQL guard passes. (2) The UI asks users to connect with a read-only database role; the read-only transaction is a second layer, not the only one. (3) Passwords are never returned by the API, logged, or stored unencrypted. (4) Results are capped at `QUERY_ROW_LIMIT` rows and the UI says when a result was cut. (5) Each connection has an `is_sample` flag used by the LLM free-tier rule. |

### Capability: SQL guard (parsing and validation)

| Item | Value |
|------|-------|
| Needed by | M1 ("sees the SQL"), §11 non-goal "no write SQL on user databases", PRD risk "wrong but plausible SQL" |
| Library / service | **sqlglot** (Postgres dialect) |
| Version | latest 30.x at implementation (30.25.0 seen, requires Python >= 3.9). Pure-Python install; the optional `sqlglot[c]` extension is not used. |
| Why this one | Pure Python, parses Postgres SQL into an AST, so the guard can check statement type and add a `LIMIT` without string hacks; also formats SQL for display. |
| Alternatives considered | pglast (uses the real Postgres parser, but a C extension tied to specific Postgres versions); relying only on the read-only transaction (rejected: one layer only, and no row limit or readable formatting). |
| Status | [LOCKED] |
| Impacts: Dockerfile | None. |
| Impacts: compose | None. |
| Impacts: network | None. |
| Impacts: repo tree | `apps/api/src/bibuilder/modules/sqlguard/` (pure functions, unit-tested with allowed and rejected SQL). |
| Config / env vars | Uses `QUERY_ROW_LIMIT`. |
| Constraints | Accept exactly one statement whose root is a `SELECT` (including `WITH` and set operations). Reject: data-modifying CTEs, `SELECT ... INTO`, locking clauses (`FOR UPDATE` etc.), DDL/DML, `COPY`, `SET`, function calls on a deny-list (e.g. `pg_sleep`, `dblink`, `pg_read_file`). Unparseable SQL is rejected. The guard runs on every query, including ones the user edits by hand. |

### Capability: Sample database for demos

| Item | Value |
|------|-------|
| Needed by | M1 (PRD MVP: demos use Kaggle sample data loaded into Postgres) |
| Library / service | Compose service **`sampledb`**: `postgres:18`, seeded at first start by SQL and CSV files in `infra/sampledb/` through `/docker-entrypoint-initdb.d`. |
| Version | `postgres:18` (same image as `db`). |
| Why this one | Keeps demo data apart from the app database, so the app never queries itself, and the demo connection uses a real read-only role like a client database would. |
| Alternatives considered | A schema inside the app `db` (fewer containers, but mixes app tables with demo data and weakens the read-only test). |
| Status | [LOCKED] |
| Impacts: Dockerfile | None (official image). |
| Impacts: compose | New service `sampledb` in `compose.yaml`: internal network only, no published port, healthcheck `pg_isready`, named volume `sampledb_data`, `infra/sampledb/` bind-mounted read-only at `/docker-entrypoint-initdb.d`. No service depends on it (user connections are made at runtime). |
| Impacts: network | api reaches it at `sampledb:5432`. No host port. |
| Impacts: repo tree | `infra/sampledb/` (init SQL creating the tables and a `sample_reader` role with `SELECT` only, plus the dataset files or a script that loads them). M1 dataset: `sampledb.csv`, 100 supply-chain rows, gitignored because its license is unconfirmed; `README.md` and `add-order-date.sh` there rebuild it. Its `Order date` column is made up. |
| Config / env vars | `SAMPLEDB_PASSWORD` (superuser for init), `SAMPLEDB_READER_PASSWORD` (role used by the demo connection). |
| Constraints | Dataset files are committed only if their license allows redistribution; otherwise `infra/sampledb/README.md` says how to download them. Reseeding needs removing `sampledb_data`, which follows the §6.3 rule (explicit, never by `down`). |
| CI / e2e fixture | `infra/sampledb/fixtures/sampledb.fixture.csv`: about 12 synthetic rows written for this repo (no third-party data, so it is committed), with the exact header and column types of `sampledb.csv`. `10-seed.sh` loads `sampledb.csv` when it exists, otherwise the fixture, and logs which one. Local demos keep the real CSV; CI and fresh clones get the fixture. The fake provider's answers and the e2e assertions are written against the fixture's values. [LOCKED] |

### Capability: Charting (web)

| Item | Value |
|------|-------|
| Needed by | M1 ("sees ... a chart") |
| Library / service | **Apache ECharts** (`echarts`), rendered through a small own hook in `apps/web/src/shared/charts/` (no third-party React wrapper). |
| Version | 6.x (6.1.0 released 2026-05-19). |
| Why this one | Owner choice: widest set of business chart types and polish for executive dashboards, which leaves room to add chart types to the spec. |
| Alternatives considered | Vega-Lite via vega-embed (more consistent grammar for an LLM to write; react-vega has an open React 19 issue); Recharts (simplest, least flexible). Wrappers `echarts-for-react` (no clear React 19 statement) and `react-use-echarts` not used: the own hook is ~30 lines. |
| Status | [LOCKED] |
| Impacts: Dockerfile | None. |
| Impacts: compose | None. |
| Impacts: network | None. |
| Impacts: repo tree | `apps/web/src/shared/charts/` (hook, spec-to-option builders with one shared theme, tree-shaken `echarts/core` registration of the supported chart types). |
| Config / env vars | None. |
| Constraints | The LLM returns a small fixed chart spec (type, x, y, series, title), never an ECharts option. The api validates it (supported type, fields that exist in the query result); the web turns it into the ECharts option. Specs never contain JavaScript functions or HTML; the web never `eval`s anything. Starting types: bar, line, area, pie, scatter, KPI. A result no supported type fits falls back to the table. |
| Cost of the fixed spec | **Less variety:** users only get the chart types and options we build, while the PRD names limited visuals in Power BI and Looker as a pain. Accepted because dashboards must stay consistent and rerun on new data. **Direction:** keep as much variety as possible without losing that consistency. Grow the spec (new types, options, company templates) rather than letting the model write raw ECharts options; every addition uses the shared theme. Each new type costs a spec change plus a builder. Calculations are not limited by this: they happen in SQL. |

### Capability: Web app shell (UI kit, routing, data fetching)

| Item | Value |
|------|-------|
| Needed by | M1 (connection form, question box, SQL view, result table and chart in one app) |
| Library / service | **shadcn/ui** components on **Tailwind CSS** (owner choice), with **TanStack Table** for the result table; **React Router** (declarative/SPA mode, no framework mode); **TanStack Query** for API calls. |
| Version | Tailwind CSS 4.x with `@tailwindcss/vite`; shadcn CLI latest at implementation (copies components into the repo); `@tanstack/react-table` 8.x; `react-router` 8.x (8.5.0 seen, React 19 supported); `@tanstack/react-query` 5.x (5.101 seen). All exact in `package-lock.json`. |
| Why this one | shadcn/ui: owner choice; components are owned source, styled with Tailwind. React Router 8 is the current major (v7 gets security fixes only). TanStack Query handles loading, error and caching for API calls without custom state code. |
| Alternatives considered | UI: Mantine 9, MUI. Routing: TanStack Router. Data fetching: plain `fetch` + React state. |
| Status | [LOCKED] |
| Impacts: Dockerfile | None (npm packages in the `web_node_modules` volume). |
| Impacts: compose | None. |
| Impacts: network | None. Client-side routes are served by the existing `/` → web rule; the SPA calls relative `/api/...` only. |
| Impacts: repo tree | `apps/web/components.json` (shadcn config, aliases pointing to `src/shared/ui`), shadcn components in `apps/web/src/shared/ui/`, Tailwind entry CSS in `apps/web/src/app/`, router and `QueryClientProvider` in `apps/web/src/app/`. |
| Config / env vars | None. |
| Constraints | shadcn commands run through `bin/dev npm` (e.g. `bin/dev npm exec shadcn add ...`), never on the host. Generated components follow the §10 lint and format rules. |

M2 source (`specs/product.md`): *"A user saves charts into a dashboard template that reruns on current data whenever it's opened."* The owner decided, at `/plan-dev M2`: charts are dragged and resized on the dashboard; each dashboard uses one fixed connection; one date range filters every chart; deleting a connection that dashboards use needs a force option. Storing dashboards uses the app database (core), so it is not a capability. Approval, sharing and logins (M3, M4) are not decided here.

### Capability: Dashboard grid (drag and resize)

| Item | Value |
|------|-------|
| Needed by | M2 ("saves charts into a dashboard template"; owner decision: drag-and-resize layout) |
| Library / service | **react-grid-layout** (React component, layout as plain JSON items `{i, x, y, w, h}`), with its responsive variant for window widths. |
| Version | 2.x (2.4.0 latest on npm, checked 2026-12-15). Peer dependency `react >= 16.3`; v2 requires React 18+ and states no React 19 limit, but no explicit React 19 statement either: confirm at `bin/dev npm install`, a failure is a change request. Exact version in `package-lock.json`. |
| Why this one | Owner choice. Made for React, typed, and its layout is plain data the api can store and return as is. |
| Alternatives considered | gridstack 14.1.1 (framework-agnostic; its React wrapper was just rewritten in 14.x, so less proven). A fixed ordered grid without a library (no drag or resize, rejected by the owner). |
| Status | [LOCKED] (owner choice) |
| Impacts: Dockerfile | None (npm package in the `web_node_modules` volume). |
| Impacts: compose | None. |
| Impacts: network | None. Dashboard routes are new `/api/...` endpoints under the existing rule. |
| Impacts: repo tree | `apps/web/src/features/dashboards/` (dashboard page and grid). The library's CSS is imported once in `apps/web/src/app/`. |
| Config / env vars | None. |
| Constraints | (1) The stored layout holds only grid positions and sizes, never library-specific options, so the library can be replaced without a data migration. (2) The api validates the layout (known chart ids, non-negative integers, width within the grid's column count) before saving it. (3) Each grid cell draws a chart with the existing `shared/charts` hook and theme, and the chart resizes when its cell does. (4) Editing the layout is a mode the user turns on, so dragging never happens by accident while presenting. |

### Capability: Date-range picker (web)

| Item | Value |
|------|-------|
| Needed by | M2 (owner decision: one date range filters every chart on a dashboard) |
| Library / service | shadcn/ui **Calendar** (range mode) in a **Popover**, added with the shadcn CLI. This brings **react-day-picker** and **date-fns**. |
| Version | react-day-picker 10.x (10.0.3 latest on npm, checked 2026-12-15, peer `react >= 16.8`); date-fns 4.x (4.4.0). Whatever the shadcn CLI installs at implementation, exact in `package-lock.json`. |
| Why this one | Owner choice. Fits the locked UI kit (shadcn/ui + Tailwind) and supports range selection out of the box. |
| Alternatives considered | Two native `<input type="date">` fields (no dependency, but look different in each browser and have no presets). |
| Status | [LOCKED] (owner choice) |
| Impacts: Dockerfile | None. |
| Impacts: compose | None. |
| Impacts: network | None. |
| Impacts: repo tree | `apps/web/src/shared/ui/calendar.tsx` and `popover.tsx` (shadcn components). |
| Config / env vars | None. |
| Constraints | (1) shadcn commands run through `bin/dev npm` (Web app shell block). (2) The picker sends whole dates (`YYYY-MM-DD`) and the range is half-open: start included, end included as a whole day (the api filters `< end + 1 day`). (3) date-fns is used only for display and picker logic; the api never relies on browser time zones. |

### Capability: Date filter injected into saved SQL

| Item | Value |
|------|-------|
| Needed by | M2 (owner decision: one date range filters every chart) |
| Library / service | Existing **sqlglot** (SQL guard block). A pure function in `modules/sqlguard/` adds the date condition to the `WHERE` of the query level where the chosen table column is read, so the filter applies before aggregation. |
| Version | Same as the SQL guard block (30.x). |
| Why this one | Owner choice: inject into `WHERE` instead of wrapping the query, so a chart can be filtered by a date column it does not output (e.g. revenue by product for one quarter). sqlglot already parses every query, so the condition is added on the syntax tree, not by string editing. |
| Alternatives considered | Wrapping the saved SQL as a subquery and filtering its output (simpler, works for any SELECT, but only when the date is an output column and only after aggregation; rejected by the owner). |
| Status | [LOCKED] (owner choice) |
| Impacts: Dockerfile | None. |
| Impacts: compose | None. |
| Impacts: network | None. |
| Impacts: repo tree | `apps/api/src/bibuilder/modules/sqlguard/` (new pure function next to the guard, unit-tested). |
| Config / env vars | None. |
| Constraints | (1) The rewritten SQL goes through the full guard again; the executor still accepts only the guarded-query type. (2) The dates come from the request as validated `date` values and enter the tree as typed literals built by sqlglot, never by string concatenation. (3) Each saved chart names its date column as `table.column`, checked against the connection schema when saved. (4) When the condition cannot be placed safely (the table is not read, appears more than once, or sits in a set operation the function does not handle), the chart runs unfiltered and shows a visible note that the date range does not apply to it; it never fails silently and never guesses. (5) Only `sqlguard` imports sqlglot. |

M3 source (`specs/product.md`): *"Executives and employees sign in with their own account, and their role decides what they can do."* The owner decided on 2026-12-20 (product.md "Decisions"): three roles (viewer, builder, admin); dashboards shared with specific people as well as the whole company; single tenant; the app's own accounts, not Google or Microsoft sign-in; no inactive-user tracking; an admin can delete a user for good, and chooses the builder who receives that user's dashboards. Accounts, sessions, roles and shares live in the app database (core). Approval learning (M4) is not decided here.

### Capability: Password hashing

| Item | Value |
|------|-------|
| Needed by | M3 ("sign in with their own account"; owner decision: the app's own accounts) |
| Library / service | **argon2-cffi** (`argon2.PasswordHasher`, Argon2id, the library's default RFC 9106 low-memory profile). |
| Version | 25.x (25.1.0 latest on PyPI, checked 2026-12-20; states Python 3.14 support). Pinned exactly in `uv.lock`. |
| Why this one | Argon2id is the current recommendation for password storage (OWASP). argon2-cffi is the reference Python binding, small, with binary wheels, and its `check_needs_rehash` lets the parameters be raised later without a migration. |
| Alternatives considered | pwdlib 0.4.x (a thin wrapper over argon2-cffi and bcrypt, still 0.x); bcrypt (older, 72-byte input limit); passlib (unmaintained). |
| Status | [LOCKED] |
| Impacts: Dockerfile | None (binary wheels). |
| Impacts: compose | None. |
| Impacts: network | None. |
| Impacts: repo tree | Used only inside `apps/api/src/bibuilder/modules/accounts/`. |
| Config / env vars | None. |
| Constraints | (1) Only `modules/accounts` imports argon2 (import-linter contract). (2) Passwords are never logged, returned or stored in any other form. (3) Hashing runs in a worker thread (`anyio.to_thread`), not on the event loop. (4) Minimum password length 12, maximum 128; no other composition rules. (5) A hash with outdated parameters is replaced at the next successful sign-in. |

### Capability: Sign-in sessions and roles (own code, no library)

| Item | Value |
|------|-------|
| Needed by | M3 (sign-in, roles, sharing; owner decisions above) |
| Library / service | No new library. A `modules/accounts` package: `users` and `sessions` tables in the app database, a FastAPI dependency that reads the session cookie and returns the current user, and a role check used by every router. |
| Version | Existing core stack (FastAPI, SQLAlchemy, Alembic). Session tokens from Python's `secrets`. |
| Why this one | Server-side sessions can be revoked at once, which a hard delete, a role change and a password reset need. The cookie rules are already locked in §7.1 (`HttpOnly`, `SameSite=Lax`, host-only, `Secure` outside local), and the SPA is same-origin, so no token handling is needed in the browser. |
| Alternatives considered | JWT in a cookie or header (cannot be revoked before it expires without a deny-list, which is a session table again). Starlette `SessionMiddleware` (signed client-side cookie, same revocation problem). fastapi-users (pulls in its own user model, routers and JWT strategy; more than three roles need). |
| Status | [LOCKED] |
| Impacts: Dockerfile | None. |
| Impacts: compose | None. |
| Impacts: network | New routes under `/api` only (`/api/auth/*`, `/api/users/*`, dashboard share routes). No new port. |
| Impacts: repo tree | `apps/api/src/bibuilder/modules/accounts/` (models, password hashing, sessions, current-user and role dependencies, users router); `apps/web/src/features/auth/` (sign-in page, route guard, user menu) and `apps/web/src/features/users/` (admin page). Alembic migrations for `users`, `sessions`, dashboard owners and shares. |
| Impacts: entry point | **Core change (approved 2026-12-20, §6.3):** a new `bin/dev create-admin` command (§6.3) that creates the first admin inside the api container, asking for the password without echo. It refuses if an admin already exists. `bin/dev e2e` and `bin/dev ci-env` create a throwaway admin for the tests in the same way. |
| Config / env vars | `SESSION_IDLE_DAYS` (default 7: a session not used for this long ends), `SESSION_MAX_DAYS` (default 30: a session ends this long after sign-in, used or not). |
| Constraints | (1) The cookie holds a random 256-bit token (`secrets.token_urlsafe(32)`); the database stores only its SHA-256, so a database leak gives no usable session. (2) Every `/api` route needs a signed-in user except `GET /api/health`, `POST /api/auth/login`; the default is "signed in", and a route opts out explicitly. (3) Roles are `viewer`, `builder`, `admin` and are checked in the api on every request; the web only hides what a role cannot do. (4) Requests that change data (`POST`, `PUT`, `PATCH`, `DELETE`) are refused when the `Origin` header is present and is not the app's own origin; with `SameSite=Lax` this is the CSRF protection. (5) Sign-in answers the same "wrong email or password" whether the email exists or not, and after 10 failed attempts an account waits 15 minutes before it can try again; the counter lives in `users`. (6) A role change, a password reset by an admin and a hard delete end all of that user's sessions at once. (7) Users are created only by an admin; there is no self sign-up and no e-mail sending, so a forgotten password is reset by an admin with a temporary password that must be changed at the next sign-in. (8) The last admin cannot be deleted or demoted, and an admin cannot delete their own account. |

M4 source (`specs/product.md`, brief `specs/briefs/M4-admin-managed-settings.md`): *"An admin changes the app's runtime settings (AI provider, model and API keys, query limits) from a settings screen, tests them before saving, and the change takes effect without a redeploy or editing `.env`."* The owner decided on 2026-12-20: runtime values live encrypted in the app database with `.env` as fallback; one shared key list encrypts both settings and connection passwords; no new or default connection (user database connections stay as they are); the values that move are the LLM settings and the query limits. Session lifetimes stay in `.env`. Embeddings and a vector store do not exist, so they are not decided here. Approval learning (M5) is not decided here.

### Capability: Runtime settings (admin-managed, own code)

| Item | Value |
|------|-------|
| Needed by | M4 ("changes the app's runtime settings ... from a settings screen ... takes effect without a redeploy") |
| Library / service | No new library. A `modules/settings` package: `settings` and `settings_audit` tables in the app database, a settings service with typed access (`RuntimeSettings`, Pydantic), admin routes and an admin page. |
| Version | Existing core stack (FastAPI, SQLAlchemy 2 async, Alembic, Pydantic v2). |
| Why this one | A key/value table with typed reads is all M4 needs: one tenant, about ten values, written only by admins. Process-local caching keeps reads off the database except for one version check per request. |
| Alternatives considered | Keep `.env` and restart on change (rejected by M4's outcome). An external secret manager such as Vault or a cloud KMS (out of scope in the brief; the deploy target is still open, §12 #1). A settings library such as Dynaconf (adds a dependency for what own code does in one module). |
| Status | [LOCKED] |
| Impacts: Dockerfile | None. |
| Impacts: compose | None. |
| Impacts: network | New routes under `/api` only: `GET /api/admin/settings`, `PUT /api/admin/settings/{key}`, `DELETE /api/admin/settings/{key}` (back to the `.env` value or default), `POST /api/admin/settings/test`. No new port. |
| Impacts: repo tree | `apps/api/src/bibuilder/modules/settings/` (models, service, router, `RuntimeSettings` schema); `apps/web/src/features/settings/` (admin page with the groups "AI models" and "Query limits"). One Alembic migration for `settings` (`key` PK, `value` text, `is_secret`, `updated_at`, `updated_by`) and `settings_audit` (`id`, `key`, `action` created/updated/deleted, `changed_by`, `changed_at`), plus a one-row version counter. |
| Impacts: entry point | None in `bin/dev` (§6.3 unchanged). One-off commands run through the existing `bin/dev uv run --no-sync python -m bibuilder.cli <command>`: `import-env-settings` (copies the runtime values below from `.env` into the database, encrypting secrets, and skips keys already stored). |
| Config / env vars | **Runtime (in the database, `.env` fallback):** `LLM_PROVIDER`, `LLM_FALLBACK_PROVIDER`, `LLM_TIER`, `GROQ_API_KEY`, `GROQ_MODEL`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `QUERY_TIMEOUT_MS`, `QUERY_ROW_LIMIT`. Secrets: the two API keys. **Bootstrap (stay in `.env` only):** `APP_ENV`, ports, `POSTGRES_*`, `SAMPLEDB_*`, `ENCRYPTION_KEYS` (next block), `SESSION_IDLE_DAYS`, `SESSION_MAX_DAYS`, `E2E_*`. `.env.example` keeps the runtime variables in a section marked "optional fallback; prefer the admin Settings page". |
| Constraints | (1) **Read order:** database value, then `.env` value, then the code default. A value read from `.env` logs a warning once per process, naming the key, never the value. The `.env` fallback is permanent (e2e and CI keep `LLM_PROVIDER=fake` in `.env` with an empty settings table). (2) **Typed access:** other modules read runtime values only through `RuntimeSettings`, from a request dependency of `modules/settings`, never raw rows or `get_settings()` for these keys (import-linter contract and a test). (3) **Cache:** the service keeps the decoded `RuntimeSettings` and the built LLM provider chain in process memory, tagged with the version counter. Each request reads the counter (one indexed select) and rebuilds both when it changed, so a change takes effect on the next request in every worker, with no TTL. Every write bumps the counter in the same transaction. (4) **Validate before save:** `PUT` runs the same check as `POST /test` first (a minimal LLM call for provider, model or key changes; a bounds check for the limits) and refuses an invalid value with a clear message, saving nothing. `POST /test` never saves. With the fake provider, the test makes no call. (5) **Fake provider guard:** `fake` is accepted as a provider, from the database or `.env`, only when `APP_ENV` is `local`, `test` or `ci` (decision 36 unchanged). (6) **Free-tier rule:** `LLM_TIER` moves to the database but the rule of constraint 3 in the LLM block is unchanged; switching to `paid` is an admin action that is audited. (7) **Secrets:** stored encrypted (next block), decrypted only inside the api when used, write-only in the API (`GET` returns a mask such as `gsk_...a3f9` and whether a value is set), never in error messages, logs or the audit table. The audit table never stores values, old or new. (8) **Logs:** a logging filter in `core` masks every known secret value in log records; a test proves a logged secret comes out masked. (9) **Access:** every settings route requires the admin role (decision 39); builders and viewers get 403. (10) **Limits:** `QUERY_TIMEOUT_MS` 1,000 to 300,000; `QUERY_ROW_LIMIT` 1 to 100,000. |

### Capability: Encryption key list and rotation (Fernet / MultiFernet)

| Item | Value |
|------|-------|
| Needed by | M4 (secret settings stored in the database; the brief asks for key rotation) |
| Library / service | Existing **`cryptography`** (already locked for connection passwords): `Fernet` and `MultiFernet` (`rotate` re-encrypts a token with the first key). No new library. |
| Version | Unchanged: `cryptography` >= 50.0.0 (decision 28). `MultiFernet` and `MultiFernet.rotate` are part of the stable Fernet API. |
| Why this one | One key list for both stored secrets means one rotation command and one variable to back up. MultiFernet decrypts with any listed key and encrypts with the first, so a new key can be added without breaking stored values. |
| Alternatives considered | A separate settings key next to `CONNECTION_ENCRYPTION_KEY` (two keys to manage, and connections would get no rotation). Envelope encryption with a KMS (deploy target open, §12 #1). |
| Status | [LOCKED] |
| Impacts: Dockerfile | None. |
| Impacts: compose | None. |
| Impacts: network | None. |
| Impacts: repo tree | Encryption moves from `modules/connections/_crypto.py` to `apps/api/src/bibuilder/core/crypto.py`, used by `modules/connections` and `modules/settings` (core imports no module, §10). |
| Impacts: entry point | None in `bin/dev`. Through `bin/dev uv run --no-sync python -m bibuilder.cli`: `generate-key` (prints a new key) and `rotate-keys` (re-encrypts every connection password and secret setting with the first key, in one transaction, and reports the counts). |
| Config / env vars | `ENCRYPTION_KEYS`: comma-separated Fernet keys, newest first; the first one encrypts. `CONNECTION_ENCRYPTION_KEY` is deprecated: while it is set it is read as one more decryption key at the end of the list, so existing connections keep working; after `rotate-keys` it can be removed. `.env.example` documents both and the `generate-key` command. |
| Constraints | (1) With no usable key, the app starts, but saving a connection or a secret setting returns the existing 503 "encryption key missing" error. (2) A value that no listed key can decrypt gives the existing 409 error for connections, and for a setting a message to enter it again; the value is never shown. (3) Rotation order: put the new key first, restart, run `rotate-keys`, then remove the old key. This is written in `.env.example` and the README. (4) Keys are never logged or returned by the API. |

---

# PART C: Cross-cutting (core, decided before the PRD)

## 9. Configuration and secrets

- Env files: `.env.example` committed (placeholders, every variable documented); `.env` gitignored and created by the developer from the example. [LOCKED]
- Secret handling: local secrets live in `.env` only; nothing secret is committed, logged or baked into images. [LOCKED] Production secrets live only in the server's `.env` (mode 600, created from `.env.prod.example`, `APP_ENV=production`); none are stored in GitHub. `ENCRYPTION_KEYS` is also kept in the owner's password manager, never next to the database backups. [LOCKED]
- Credentials for user databases and LLM keys are handled by their capability blocks (Part B), never in core settings defaults. [LOCKED]
- **M4 change [LOCKED]:** runtime values that an admin manages (LLM settings and keys, query limits) may live in the app database, with secrets encrypted by `ENCRYPTION_KEYS`, and `.env` as fallback. Bootstrap values (database, ports, `APP_ENV`, encryption keys, sessions, e2e) stay in `.env` only. Details in Part B, "Runtime settings".

## 10. Conventions

- **Code style / linter / formatter:**
  - api: **ruff** for lint and format (line length 100, rule sets `E,F,I,B,UP,SIM,RUF,ASYNC`). [LOCKED]
  - web: **ESLint** flat config with `typescript-eslint` and `eslint-plugin-react-hooks`, **Prettier** for formatting. [LOCKED]
- **Static analysis:**
  - api: **mypy `--strict`** (with the Pydantic plugin); **import-linter** contracts enforce module boundaries (`modules.*` may import `core` but not each other's internals; `core` imports no module). [LOCKED]
  - web: `tsc --noEmit` with `strict: true`. [LOCKED]
- **Testing stack and where tests run:** api: **pytest** + pytest-asyncio + httpx `AsyncClient`, against a dedicated test database in the `db` service. web: **Vitest** + Testing Library (jsdom). All tests run inside containers through `bin/dev test`. [LOCKED]
- **End-to-end tests:** **Playwright** (`@playwright/test` 1.66.x, pinned exactly in `e2e/package-lock.json`), Chromium only. They run in an `e2e` compose service built from `mcr.microsoft.com/playwright:v<same version>-noble` (its bundled Node, not the web app's Node 26), only in the e2e project, never in the dev stack. Base URL `http://proxy` over the internal network. Journeys drive the real UI, api and databases; only the LLM is replaced, by the fake provider (Part B, LLM block). Each test creates the data it needs (no order between spec files). Traces and the HTML report are kept only on failure, in `e2e/playwright-report/` and `e2e/test-results/` (gitignored). [LOCKED]
- **Commit / branch convention:** **Conventional Commits** (`type(scope): subject`, scopes `api`, `web`, `infra`, `docs`); short-lived branches merged into `main` by PR. [LOCKED]
- **CI:** **GitHub Actions**, `.github/workflows/ci.yml`, on `pull_request` and on `push` to `main`, `ubuntu-latest`, concurrency per branch with cancel-in-progress. Only Docker and bash are used on the runner (§2): every step is a `bin/dev` command. Job `checks`: `bin/dev lint`, `bin/dev typecheck`, `bin/dev test` (api and web). Job `e2e`: `bin/dev e2e`, uploading the Playwright report as an artifact when it fails. `.env` is created from `.env.example` with throwaway values (a Fernet key generated in a container, fake LLM); no repository secrets and no LLM keys exist in CI. Third-party actions are pinned to a commit SHA; workflow `permissions: contents: read`. [LOCKED]

## 11. Non-goals

- No microservices: one `api` service, modular inside. [LOCKED]
- No Kubernetes: infra stays Compose-based. [LOCKED]
- No SSR / Next.js: the frontend is a client-rendered Vite SPA. [LOCKED]
- No write SQL on user databases: generated SQL never mutates a database users connect for querying (read-only by design). [LOCKED]
- No reliance on host toolchains (see §2). [LOCKED]

## 12. Open questions

| # | Question | Blocks |
|---|----------|--------|
| 6 | Exact DuckDNS name for `APP_DOMAIN`? | First deploy (not the implementation) |

## 13. Change log

| Date | Change | Reason |
|------|--------|--------|
| 2026-12-10 | Core foundations drafted (Part A, Part C, §14) | `/plan-foundations` core interview with the owner |
| 2026-12-10 | Core approved; all proposed defaults locked; status set to approved | Owner approval at review |
| 2026-12-11 | Part B for M1: LLM provider (Gemini + Groq, own adapter), user database connections, SQL guard, sample database, charting (ECharts), web shell (shadcn/ui + Tailwind, React Router, TanStack Query/Table) | `/plan-foundations --capabilities M1`; LiteLLM rejected after its 2026 PyPI compromises |
| 2026-12-11 | All M1 Part B items approved and locked | Owner approval at review |
| 2026-12-13 | LLM order changed to Groq `openai/gpt-oss-120b` first, Gemini `gemini-4-hydrogen` fallback (§12 #3 closed) | Owner decision: strict JSON schema, published free limits, no prompt retention by default |
| 2026-12-13 | M1 dataset chosen: supply-chain CSV with a made-up `Order date`, not committed (§12 #4 closed); §12 #5 opened | Owner decision; license unconfirmed and the repo is public |
| 2026-12-13 | Model returns a fixed chart spec instead of a full ECharts option (§12 #5 closed); its cost in variety noted in the charting block | Owner decision: consistent dashboards and strict JSON output, while keeping as much chart variety as possible |
| 2026-12-14 | Gemini fallback model changed from `gemini-4-hydrogen` to `gemini-3.5-flash-lite` | Owner decision: on the 10 F004 questions `gemini-4-hydrogen` was overloaded (5 of 10, then 0 of 10) and its free tier allows 20 requests/day; `gemini-3.5-flash-lite` got 8 of 10, with no wrong answer. Evidence: `specs/evidence/F004/` |
| 2026-12-15 | Part B for M2: dashboard grid (react-grid-layout), date-range picker (shadcn Calendar), date filter injected into saved SQL with sqlglot | `/plan-foundations --capabilities M2`, after the owner chose drag-and-resize, a dashboard-wide date range and `WHERE` injection at `/plan-dev M2` |
| 2026-12-15 | All M2 Part B items, constraints included, approved and locked | Owner approval at review |
| 2026-12-19 | CI added (GitHub Actions, PR + push to `main`, reusing `bin/dev`), replacing the locked "CI: none for now" (§12 #2 closed); Playwright e2e in a root `e2e/` project run by `bin/dev e2e` in its own compose project; fake LLM provider (`LLM_PROVIDER=fake`, non-prod only); committed synthetic sample-data fixture | Owner request: CI with e2e for three journeys (add a connection, ask a question and get SQL results, create a dashboard from results) without calling a real LLM. Owner chose these options in the change-request interview |
| 2026-12-19 | CI, e2e, fake provider and fixture items approved and locked | Owner approval at review |
| 2026-12-20 | Part B for M3 proposed: password hashing (argon2-cffi), sign-in sessions and roles (own code, server-side sessions); core change proposed: `bin/dev create-admin` | `/plan-foundations --capabilities M3`, after the owner's M3 account decisions of 2026-12-20 (product.md "Decisions") |
| 2026-12-20 | M3 Part B items and the `bin/dev create-admin` core change approved and locked | Owner approval at review |
| 2026-12-20 | Part B for M4 proposed: runtime settings (own code, database first with `.env` fallback), encryption key list with rotation (MultiFernet, `ENCRYPTION_KEYS`); change proposed to locked §9, the LLM block and the connections block | `/plan-foundations --capabilities M4`, after the owner's choices: database with `.env` fallback, one shared key list, no new connection, LLM settings and query limits move |
| 2026-12-20 | M4 Part B items and the changes to §9, the LLM block and the connections block approved and locked | Owner approval at review |
| 2026-12-21 | Deploy target chosen: one OCI VM with Docker Compose (§12 #1 closed). HTTPS by nginx's ACME module, arm64 images built by GitHub Actions on GHCR, nightly backups to OCI Object Storage. Production details proposed in §5.3, §6.4, §7.3 and §9 | Owner approved the target and chose these options in the change-request interview |
| 2026-12-21 | All production details (§1, §5.3, §6.4, §7.3, §9) approved and locked | Owner approval at review |

## 14. Scaffold acceptance (F000)

F000 has no separate spec. Its spec is Part A plus this checklist. `/implement F000` is done only when every line has evidence.

- [ ] The stack builds and starts with only Docker (Engine + Compose v2) and bash on the host. No Python, uv, Node or npm is used from the host at any step.
- [ ] The repo tree matches §4.
- [ ] Both Dockerfiles are single-stage, use the base images in §5.1 and run as a non-root user built from `HOST_UID`/`HOST_GID`; files created in bind mounts are owned by the host user.
- [ ] The venv lives in `/opt/venv` and `node_modules` in a named volume; no `.venv/` or `node_modules/` appears in the working tree.
- [ ] Compose services match §6.1; only `proxy` (and optionally `db`) is published, on `127.0.0.1`; all healthchecks pass (`docker compose ps` shows healthy).
- [ ] `http://localhost:8080/` serves the React app; editing a component hot-reloads through the proxy (HMR websocket works).
- [ ] `http://localhost:8080/api/health` returns `200` with a JSON body that includes a successful database check.
- [ ] Editing a Python file reloads uvicorn without restarting the container.
- [ ] `bin/dev migrate upgrade head` runs Alembic against Postgres 18 (an empty initial revision is fine).
- [ ] The wrapper (§6.3) works for: up, down, logs, sh, test, lint, fmt, typecheck, migrate, psql; `down` keeps volumes; `reset-db` asks for confirmation.
- [ ] api: `ruff check`, `ruff format --check`, `mypy --strict`, `lint-imports` and `pytest` pass inside the container (at least one test for `/api/health`).
- [ ] web: `eslint`, `prettier --check`, `tsc --noEmit` and `vitest run` pass inside the container (at least one component test).
- [ ] `.env.example` exists with placeholders and comments; `.env` is gitignored; the stack boots from a fresh `cp .env.example .env`.
- [ ] README documents prerequisites (Docker only) and the `bin/dev` commands.

---

## How commands must use this file

1. Read section 0, Part A and Part C before doing anything else. Read Part B blocks only when relevant to the current work.
2. Treat **[LOCKED]** items and section 0 as immutable.
3. For any **[OPEN]** or empty field that the current task depends on, ask the owner before proceeding. Never invent a value.
4. A feature that needs a capability missing from Part B: stop and run `/plan-foundations --capabilities <milestone|brief>`. Ordinary libraries inside the established stack do not need a block.
5. A change to a core principle (Part A or C): run `/plan-foundations <change>`. Get approval, then record it in section 13.
6. `/implement` follows sections 4 to 7 exactly, and section 14 for F000.
