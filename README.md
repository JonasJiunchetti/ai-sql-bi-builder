# ai-sql-bi-builder

AI-to-SQL BI builder: ask questions about your data in natural language and get SQL, charts and dashboards.

> Status: milestone M1 in progress, see the [roadmap](specs/roadmap.md). There is no login yet: run it on your own machine only. Engineering decisions live in [`docs/foundations.md`](docs/foundations.md); product and feature specs in [`specs/`](specs/).

## Prerequisites

Only **Docker** (Engine + Compose v2) and **bash**. Python, uv, Node and npm run inside the containers; nothing from the host is used.

## Quick start

```bash
cp .env.example .env
bin/dev up
bin/dev migrate
```

Create `CONNECTION_ENCRYPTION_KEY` with the command shown in `.env`, paste it there and run `bin/dev up` again. Without it the app runs but cannot save connections.

To ask questions in plain language, set `GROQ_API_KEY` and, for the fallback, `GEMINI_API_KEY`. Both have free tiers. With `LLM_TIER=free` the app only answers questions about connections marked as sample data, because free tiers may keep what they receive. Writing SQL works without any key.

Open <http://localhost:8080> (the React app: add the sample database or your own read-only Postgres connection, then ask questions or run SELECT queries on it) and <http://localhost:8080/api/health> (API + database check). API docs: <http://localhost:8080/api/docs>.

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
| `bin/dev psql [args]` | psql against the dev database |
| `bin/dev uv <args>` | uv inside the api container (e.g. `bin/dev uv add httpx`) |
| `bin/dev npm <args>` | npm inside the web container (e.g. `bin/dev npm install zod`) |
| `bin/dev reset-db` | Drop the database volume (asks for confirmation) |
| `bin/dev reset-sampledb` | Reload the sample database (asks for confirmation) |

Without a service argument, `test`, `lint`, `fmt` and `typecheck` run for both api and web.

## License

MIT
