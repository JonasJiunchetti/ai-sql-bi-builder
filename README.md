# ai-sql-bi-builder

AI-to-SQL BI builder: ask questions about your data in natural language and get SQL, charts and dashboards.

> Status: milestones M1 to M4 are done, see the [roadmap](specs/roadmap.md). Engineering decisions live in [`docs/foundations.md`](docs/foundations.md); product and feature specs in [`specs/`](specs/). To run the app on a server, see [`docs/deploy.md`](docs/deploy.md).

## Prerequisites

Only **Docker** (Engine + Compose v2) and **bash**. Python, uv, Node and npm run inside the containers; nothing from the host is used.

## Quick start

```bash
cp .env.example .env
bin/dev up
bin/dev migrate
bin/dev create-admin
```

`bin/dev create-admin` asks for the first admin's email, name and password (12 to 128 characters, typed twice without echo). Everyone signs in with their own account; admins add the other users in the app. Run it once: it refuses when an admin exists. Dashboards saved before sign-in existed are given to this admin.

Create an encryption key with `bin/dev uv run --no-sync python -m bibuilder.cli generate-key`, put it in `ENCRYPTION_KEYS` in `.env` and run `bin/dev up` again. Without it the app runs but cannot save connections. Back the key up with the database: stored passwords cannot be read without it. An `.env` from before M4 with `CONNECTION_ENCRYPTION_KEY` keeps working; that key is read as the last one in the list.

To replace a key, put the new key first in `ENCRYPTION_KEYS` (`new,old`), run `bin/dev up`, then `bin/dev uv run --no-sync python -m bibuilder.cli rotate-keys`, which encrypts every stored secret (connection passwords and saved AI keys) again with the first key in one transaction and prints how many it changed. Then remove the old key and run `bin/dev up`.

The query limits and AI values (`QUERY_*`, `LLM_*`, `GROQ_*`, `GEMINI_*`) can be saved in the app by an admin, on the **Settings** page: it shows where each value comes from (saved, `.env` or default), shows keys only masked, tests a provider key and model before saving, and resets a value to `.env`. A saved value wins over `.env` and applies on the next request, with no restart. `.env` stays an optional fallback, and the app logs a warning naming each value it still reads from there. To copy the `.env` values into the database once, run `bin/dev uv run --no-sync python -m bibuilder.cli import-env-settings`: it skips keys already stored, refuses invalid values (listed in its output) and can be run again. Saved AI keys are encrypted like connection passwords, and `rotate-keys` encrypts them again too.

To ask questions in plain language, set `GROQ_API_KEY` and, for the fallback, `GEMINI_API_KEY`. Both have free tiers. With `LLM_TIER=free` the app only answers questions about connections marked as sample data, because free tiers may keep what they receive. Writing SQL works without any key.

Open <http://localhost:8080> (the React app: add the sample database or your own read-only Postgres connection, then ask questions or run SELECT queries on it) and <http://localhost:8080/api/health> (API + database check). API docs (signed in): <http://localhost:8080/api/docs>.

The demo data is not in the repository: see [`infra/sampledb/README.md`](infra/sampledb/README.md).

After pulling changes, compare your `.env` with `.env.example`: new features add variables. Then run `bin/dev up` and `bin/dev migrate`.

If port 8080 or 5432 is busy on your machine, change `APP_PORT` / `DB_PORT` in `.env`.

## `bin/dev` commands

| Command | What it does |
|---|---|
| `bin/dev up` | Build and start the stack, wait until healthy |
| `bin/dev down` | Stop the stack (volumes are kept) |
| `bin/dev logs [service]` | Follow logs |
| `bin/dev ps` | Show service status |
| `bin/dev sh <api\|web>` | Shell inside a service |
| `bin/dev build` | Rebuild images |
| `bin/dev test [api\|web]` | pytest / vitest |
| `bin/dev lint [api\|web]` | ruff + import-linter / eslint + prettier check |
| `bin/dev fmt [api\|web]` | ruff format + fix / prettier write |
| `bin/dev typecheck [api\|web]` | mypy --strict / tsc --noEmit |
| `bin/dev migrate [args]` | Alembic (default `upgrade head`) |
| `bin/dev create-admin` | Create the first admin (refuses when one exists) |
| `bin/dev psql [args]` | psql against the dev database |
| `bin/dev uv <args>` | uv inside the api container (e.g. `bin/dev uv add httpx`) |
| `bin/dev npm <args>` | npm inside the web container (e.g. `bin/dev npm install zod`) |
| `bin/dev e2e [playwright args]` | Run the Playwright end-to-end tests in a throwaway stack (see below) |
| `bin/dev ci-env` | Create `.env` from `.env.example` with throwaway secrets, the e2e admin's password and the fake LLM (refuses if `.env` exists) |
| `bin/dev reset-db` | Drop the database volume (asks for confirmation) |
| `bin/dev reset-sampledb` | Reload the sample database (asks for confirmation) |

Without a service argument, `test`, `lint`, `fmt` and `typecheck` run for both api and web.

## End-to-end tests and CI

`bin/dev e2e` runs the Playwright tests (`e2e/`, Chromium) against a separate compose project, `ai-sql-bi-builder-e2e`, with its own volumes, the proxy on `127.0.0.1:${E2E_PORT:-8081}`, `APP_ENV=test` and the fake LLM (`LLM_PROVIDER=fake`, no real model is called). It builds and starts that stack, migrates, creates a throwaway admin for that stack only (`E2E_ADMIN_EMAIL`, and `E2E_ADMIN_PASSWORD` from `.env` or made up for the run), runs the tests (each journey signs in through `/api/auth/login`) in a Playwright container, then removes the project's containers and volumes even when tests fail, and exits with Playwright's code. The dev stack is not touched. Extra arguments go to Playwright, e.g. `bin/dev e2e tests/smoke.spec.ts`. The HTML report and traces of failures are left in `e2e/playwright-report/` and `e2e/test-results/`.

GitHub Actions (`.github/workflows/ci.yml`) runs on every pull request and on pushes to `main`: job `checks` (`bin/dev lint`, `typecheck`, `test`) and job `e2e` (`bin/dev e2e`, uploading the report when it fails). Both start with `bin/dev ci-env`; no secrets or LLM keys are used. Job `production` runs `infra/prod-test/run.sh`: it builds the production images, starts `compose.prod.yaml` in a throwaway project with a test certificate server, and tests HTTPS and `bin/prod`. It also runs locally, with Docker, git, curl and openssl.

When CI passes on `main`, `.github/workflows/release.yml` publishes the production images to GHCR, tagged with the commit SHA.

## License

MIT
