# Architecture: shared technical decisions

Decisions that several features share and that [foundations](foundations.md) does not already cover. Stack, containers, network, conventions and capabilities live there and are not repeated here.

Tags: **Observed** (already in the repo), **Proposed** (new in the M1 plan, approved together with it).

## Observed conventions

| Area | Convention | Example |
|---|---|---|
| API module | One package per domain. Internals are `_private.py`; the package `__init__` exports the public API. Checked by import-linter. | `apps/api/src/bibuilder/modules/health/` |
| Routers | Each module exports `router`; `create_app()` mounts it under `/api`. | `apps/api/src/bibuilder/main.py` |
| App database | Async SQLAlchemy session through the `get_session` dependency; ORM models extend `Base`. | `apps/api/src/bibuilder/core/db.py` |
| Settings | One `Settings` class, read through `get_settings()`. | `apps/api/src/bibuilder/core/config.py` |
| Logging | Module-level `logging.getLogger(__name__)`. | `modules/health/_router.py` |
| API tests | `client` fixture against a migrated test database; `dependency_overrides` for failures. | `apps/api/tests/conftest.py`, `tests/api/test_health.py` |
| Web feature | `features/<name>/Component.tsx` with a co-located test that stubs `fetch`. | `apps/web/src/features/health/` |
| API calls (web) | Relative `/api` URLs through `shared/api/client.ts`. Only `getJson` exists today. | `apps/web/src/shared/api/client.ts` |

There is no example yet of an ORM model, a write endpoint, an error body, or client-side routing. The proposals below set those patterns.

## Modules (proposed)

| Module (api) | Responsibility | Uses |
|---|---|---|
| `connections` | Stored connections, password encryption, schema introspection, read-only executor | `sqlguard` |
| `sqlguard` | Pure functions: SQL text in, guarded query or rejection out | none |
| `llm` | `LLMProvider` interface, Groq and Gemini adapters, fallback | `charts` (spec schema only) |
| `charts` | Chart spec schema and its validation against result columns | none |
| `questions` | Orchestrates question → SQL → result → chart | all of the above |

```text
question ─▶ questions ─▶ llm ─▶ sqlguard ─▶ connections (read-only executor) ─▶ user database
                                                     │
                              charts (validate spec) ◀┘ ─▶ SQL + table + chart to the browser
```

**The executor accepts only the guarded-query type that `sqlguard` produces, never a string.** This makes "the guard runs on every query" a type rule instead of a habit.

## Data ownership (proposed)

- The app database stores connections only. Questions, SQL and results are not persisted in M1; saving is M2.
- User data is read per request, returned to the browser and never stored or logged.
- **The LLM receives the question and the schema only:** table and column names, types, comments and keys. It never receives rows or column values in M1. Useful category values can be described in column comments, as the sample database does.

## API conventions (proposed)

- **Errors:** `{"detail": {"code": "<snake_case>", "message": "<text for the user>"}}`. Request-validation errors keep FastAPI's default `422` body. The web client reads `code` and `message` into `ApiError`.
- **Result shape:** `{"columns": [{"name", "kind"}], "rows": [[...]], "truncated": bool}`.
  - `kind` is `number`, `text`, `date`, `datetime`, `boolean` or `other`.
  - Rows are arrays, so duplicate column names survive.
  - `bigint` and `numeric` values travel as strings to keep their precision; dates use ISO 8601; SQL `NULL` is `null`.
- **Time budget:** nginx cuts a request at 60 s by default. Each LLM call times out at 20 s, SDK retries are off, and there is at most one fallback. With the 15 s query timeout the worst case is about 55 s.

## Security (proposed)

- M1 has no login. It is safe only because the proxy listens on `127.0.0.1`. **Do not deploy or expose it before authentication exists.**
- Layers for user SQL: read-only database role (asked of the user), guard, `READ ONLY` transaction, `statement_timeout`, row cap.
- Never log passwords, API keys, prompts or result rows. Never give a secret a `VITE_` prefix: Vite would ship it to the browser.

## Testing (proposed)

- Automated tests never call a real LLM: adapters are tested with stubbed SDK responses and `questions` with a fake provider.
- Executor and introspection tests run against the test database in the `db` service, using a read-only role created by a fixture.
- Every feature passes `bin/dev test`, `bin/dev lint` and `bin/dev typecheck`.
- Answer quality is checked by hand with a fixed question set ([F004](../specs/features/004-ask-in-plain-language.md)).

## To validate

- `groq`, `google-genai` and `sqlglot` on Python 3.14: confirmed when they are added. A failure is a foundations change.
- Whether schema alone, without values, gives good enough SQL: measured in F004.
